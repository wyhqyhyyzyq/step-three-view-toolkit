"""Offline geometry, layout and saved-file checks. Use a new directory, without -O."""

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import ezdxf
import pymupdf
from ezdxf import bbox
from shapely.geometry import Polygon, box
from test_models import build

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

PLATE = [
    "4×Ø7.00",
    "9.00",
    "10.00",
    "12.00",
    "23.00",
    "28.00",
    "28.00",
    "47.00",
    "70.00",
    "7.00",
    "46.00",
    "94.00",
]
BLOCK = ["60.00", "36.00", "12.00"]
MODELS = {
    "plain": BLOCK,
    "off": BLOCK + ["Ø6.00", "8.00", "14.00"],
    "rotate": BLOCK + ["Ø6.00", "8.00", "14.00"],
    "array-slot": PLATE,
    "rotate-slot": PLATE,
    "pair": BLOCK + ["Ø6.00", "Ø10.00", "9.00", "15.00", "27.00", "42.00"],
    "blind": BLOCK + ["Ø9.00", "7.00", "14.00", "21.00"],
    "step": BLOCK + ["Ø12.00", "Ø6.00", "4.00", "15.00", "20.00"],
    "bush": ["Ø12.00", "Ø22.00", "35.00"],
    "blind-bush": ["Ø12.00", "Ø24.00", "55.00", "20.00"],
    "shaft": ["12.00", "66.00", "Ø28.00", "Ø16.00"],
    "bevel": ["45.00°", "8.00", "8.00", "33.00", "60.00"],
    "round": ["7.00", "36.00", "72.00", "4×R5.00"],
    "dense": BLOCK + ["3×Ø4.00", "10.00", "10.00", "16.00", "17.00", "21.00", "23.00"],
    "tube": ["54.00", "66.00", "R32.00", "Ø12.00", "Ø9.00"],
    "bar": ["52.00", "64.00", "R32.00", "Ø8.00"],
    "two": [],
}
CUTS = {
    "off": [648],
    "rotate": [648],
    "array-slot": [560],
    "rotate-slot": [560],
    "pair": [600, 648],
    "blind": [657],
    "step": [624],
    "bush": [350],
    "blind-bush": [1080],
    "dense": [672],
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def close(a, b):
    assert math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6), (a, b)


def check(path, stage, mode, **options):
    from annotation import verify
    from automatic import auto_job

    name = path.stem
    stage.mkdir()
    before = sha(path)
    summary = auto_job({"source": path, "mode": mode, **options}, stage)
    report = read(stage / "review.json")
    geo = read(stage / "geometry.json")
    meta = read(stage / "sheet_data.json")
    dims = read(stage / "dimensions.json")
    assert sha(path) == before == report["source_sha256"] == dims["source_sha256"] == geo["sha256"]
    assert all(sha(stage / k) == v for k, v in report["files_sha256"].items())
    assert sha(stage / "base.dxf") == meta["base_sha256"] and sha(stage / "sheet.dxf") == meta["sheet_sha256"]
    assert (
        report["first_angle"] and report["manual_review_required"] and report["status"] == "review_required"
    )
    assert not report["model_association_verified"] and not report["manual_approval"] and report["warnings"]
    if name != "two":
        assert set(report["engines"]) == {"draftwright", "quiddity"}
        assert all(t["ok"] for t in report["engines"].values()), report["engines"]
    items = dims["items"]
    labels = [item["displayed"][0] for item in items]
    assert sorted(labels) == sorted(MODELS[name]), (name, mode, labels, summary["coverage_gaps"])
    assert all(re.fullmatch(r"(?:\d+×)?[ØR]?\d+\.\d{2}°?", value) for value in labels)
    assert len(items) == summary["requested_dimensions"] == summary["dimension_count"]
    assert report["by_view"] == dict(Counter(d["view"] for d in items))
    if name not in ("tube", "bar", "two"):
        assert not report["coverage_gaps"], report["coverage_gaps"]
    else:
        assert report["coverage_gaps"], "Keep unresolved surfaces or multiple solids visible."
    dxf = ezdxf.readfile(stage / "sheet.dxf")
    assert dxf.units == 4 and not dxf.audit().has_errors
    m = dxf.modelspace()
    assert {e.dxf.handle for e in m.query("DIMENSION")} == set(report["verified_handles"])
    boxes = []
    for d in items:
        assert d["points_verified"]
        verify(dxf, d)
        if d["kind"] in ("horizontal", "vertical"):
            for e in dxf.entitydb[d["dimension_handle"]].virtual_entities():
                if e.dxftype() == "LINE":
                    v = e.dxf.end - e.dxf.start
                    assert min(abs(v.x), abs(v.y)) < 1e-6, (name, d["displayed"], v)
        rect = box(*d["text_box_paper_mm"])
        assert not any(rect.intersects(b) for b in boxes)
        boxes.append(rect)
    bounds = {
        k: bbox.extents(dxf.entitydb[e["dxf_handle"]] for e in v["visible"]) for k, v in geo["views"].items()
    }
    main, top, left = (bounds[k] for k in ("front", "top", "left"))
    for a, b in [
        (main.extmin.x, top.extmin.x),
        (main.extmax.x, top.extmax.x),
        (main.extmin.y, left.extmin.y),
        (main.extmax.y, left.extmax.y),
        (top.size.y, left.size.x),
    ]:
        close(a, b)
    assert main.extmin.y > top.extmax.y and main.extmax.x < left.extmin.x
    with pymupdf.open(stage / "sheet.pdf") as pdf:
        assert len(pdf) == 1
        assert (
            abs(pdf[0].rect.width * 25.4 / 72 - 420) < 0.001
            and abs(pdf[0].rect.height * 25.4 / 72 - 297) < 0.001
        )
    assert (stage / "sheet.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    expected = CUTS.get(name, []) if mode == "professional" or name in {"blind", "step", "blind-bush"} else []
    sections = report["sections"]
    assert len(sections) == len(expected), (name, sections)
    if sections:
        assert not any(d["kind"] == "diameter" for d in items)
        for d in items:
            if "Ø" in d["displayed"][0]:
                assert d["true_diameter"] and d["cylinder_face"] is not None
                assert all(
                    dxf.entitydb[d[k]].dxf.layer in ("OUTLINE", "SECTION") for k in ("edge_a", "edge_b")
                )
    for cut, area in zip(sections, expected, strict=True):
        close(cut["material_area_mm2"], area)
        polygons = [
            Polygon([(x, y) for x, y, _ in dxf.entitydb[h].paths[0].vertices]) for h in cut["hatches"]
        ]
        close(sum(p.area for p in polygons), area)
        assert cut["id"] in [e.dxf.text for e in m.query("TEXT")]
    if name in ("array-slot", "rotate-slot"):
        close(summary["net_volume_mm3"], 7 * (94 * 46 - 4 * math.pi * 3.5**2 - 18 * 10 - 25 * math.pi))
        split = (
            {"front": 4, "top": 4, "left": 3, "section_A": 1}
            if expected
            else {"front": 5, "top": 4, "left": 3}
        )
        assert report["by_view"] == split, report["by_view"]
        assert all(d["view"] == "front" for d in items if d["feature"].startswith("slots/"))
        for d in items:
            if "孔距" in d["feature"]:
                assert len(d["axes"]) == 2 and d["view"] in ("top", "left")
        assert "4×Ø7.00" in labels
        diam = items[labels.index("4×Ø7.00")]
        assert diam["view"] == ("section_A" if expected else "front")
        assert len(diam["sources"]) == 4
        if expected:
            # A changed anchor or wall must invalidate a previously valid readback.
            wall = dxf.entitydb[diam["edge_a"]]
            wall.dxf.end = wall.dxf.end + (0.25, 0, 0)
            try:
                verify(dxf, diam)
            except ValueError:
                pass
            else:
                raise AssertionError("modified section wall accepted")
    if name in ("bar", "tube"):
        length = 44 + 16 * math.pi
        close(geo["path"]["length_mm"], length)
        close(geo["path"]["volume_over_area_mm"], length)
        close(summary["net_volume_mm3"], length * math.pi * (16 if name == "bar" else 36 - 4.5**2))
    if name == "two":
        assert summary["net_volume_mm3"] is None and summary["solid_count"] == 2
    return {
        "case": name,
        "mode": mode,
        "views": report["by_view"],
        "labels": labels,
        "cut_area_mm2": expected,
        "coverage_gaps": summary["coverage_gaps"],
    }


def main():
    if not __debug__:
        raise RuntimeError("运行回归测试时请去掉 -O。")
    parser = argparse.ArgumentParser(description="新建合成测试集并验证投影、尺寸、断面与回读")
    parser.add_argument("--workspace", required=True, type=Path)
    root = parser.parse_args().workspace.resolve()
    root.mkdir(parents=True, exist_ok=False)
    build(root / "models")
    cases = []
    for mode, names in (
        ("professional", MODELS),
        ("quote", ["array-slot", "rotate-slot", "off", "blind", "blind-bush", "step"]),
    ):
        for name in names:
            result = check(root / "models" / (name + ".step"), root / (mode + "-" + name), mode)
            cases.append(result)
            print(mode, name, "OK", result["views"], flush=True)
    fixed = check(
        root / "models" / "off.step", root / "fixed-top", "professional", front=(0, -1, 0), right=(1, 0, 0)
    )
    assert read(root / "fixed-top" / "review.json")["section"]["parent"] == "top"
    cases.append({**fixed, "case": "specified-top"})
    (root / "regression.json").write_text(
        json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(cases)} cases passed")


if __name__ == "__main__":
    main()
