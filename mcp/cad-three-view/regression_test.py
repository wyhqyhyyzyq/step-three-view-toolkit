"""Offline geometry, layout and saved-file checks. Use a new directory, without -O."""

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from collections import Counter
from io import StringIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import ezdxf
import pymupdf
from ezdxf import bbox
from shapely.geometry import Polygon, box
from test_models import build

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

PLATE = [
    "4×Ø7.00",
    "10.00",
    "28.00",
    "28.00",
    "70.00",
    "7.00",
    "46.00",
    "94.00",
]
BLOCK = ["60.00", "36.00", "12.00"]
MODELS = {
    "plain": BLOCK,
    "fractional": ["61.24", "32.37", "6.35", "Ø4.50", "14.12", "7.63"],
    "half": ["60.01", "33.88", "4.13"],
    "cross": ["60.00", "36.00", "20.00", "Ø12.00", "Ø6.00", "30.00", "18.00", "10.00"],
    "four-rows": ["128.00", "96.00", "8.00", "Ø10.00", "Ø6.00", "12.00", "36.00", "36.00", "60.00", "84.00"],
    "overlap": [],
    "off": BLOCK + ["Ø6.00", "8.00", "14.00"],
    "rotate": BLOCK + ["Ø6.00", "8.00", "14.00"],
    "array-slot": PLATE,
    "shift-slot": PLATE + ["12.00", "47.01"],
    "mounting-plate": [
        "136.00",
        "76.00",
        "16.00",
        "8×Ø7.00",
        "8×⌴Ø12.00 ↧ 6.00",
        "2×Ø10.00 ↧ 8.00",
        "12.00",
        "56.00",
        "3×36.00(=108.00)",
        "2×R7.00",
        "4×C4.00",
    ],
    "rotate-slot": PLATE,
    "pair": BLOCK + ["Ø6.00", "Ø10.00", "9.00", "15.00", "27.00", "42.00"],
    "blind": BLOCK + ["Ø9.00 ↧ 7.00", "14.00", "21.00"],
    "step": BLOCK + ["⌴Ø12.00 ↧ 4.00", "Ø6.00", "15.00", "20.00"],
    "bush": ["Ø12.00", "Ø22.00", "35.00"],
    "blind-bush": ["Ø12.00", "Ø24.00", "55.00", "20.00"],
    "shaft": ["12.00", "66.00", "Ø28.00", "Ø16.00"],
    "twin-slots": ["92.00", "56.00", "7.00", "2×29.00", "2×8.00", "37.50", "13.00", "38.00"],
    "mixed-corners": ["3×C4.00", "C6.00", "8.00", "60.00", "100.00"],
    "inclined-corners": ["4×4.00", "4×30.00°", "8.00", "60.00", "100.00"],
    "bevel": ["C8.00", "8.00", "33.00", "60.00"],
    "round": ["7.00", "36.00", "72.00", "4×R5.00"],
    "dense": BLOCK + ["3×Ø4.00", "10.00", "10.00", "16.00", "17.00", "21.00", "23.00"],
    "tube": ["54.00", "66.00", "R32.00", "Ø12.00", "Ø9.00"],
    "bar": ["52.00", "64.00", "R32.00", "Ø8.00"],
    "two": [],
}
CUTS = {
    "off": [648],
    "fractional": [(61.24 - 4.50) * 6.35],
    # The side bore opens into the main circle. Subtract the union, not the two areas twice.
    "cross": [48 * 20, 60 * 36 - 36 * math.pi - 6 * 18 + 3 * math.sqrt(27) + 6 * math.pi],
    "four-rows": [118 * 8, 122 * 8],
    "rotate": [648],
    "array-slot": [560, 560],
    "shift-slot": [560, 560],
    "mounting-plate": [136 * 16 - 4 * (7 * 10 + 12 * 6), (136 - 56) * 16 - 2 * 10 * 8, 1608],
    "rotate-slot": [560, 560],
    "pair": [600, 648],
    "blind": [657],
    "step": [624],
    "bush": [350],
    "blind-bush": [1080],
    "dense": [672, 672],
    "twin-slots": [(92 - 29) * 7] * 2,
    "tube": [3 * (44 + 16 * math.pi)],
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def close(a, b):
    assert math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-6), (a, b)


def check_sections(stage, name, doc, geo, meta, report):
    from section_visibility import verify_visibility
    from selection import View

    views = {k: View(doc, v, k, meta) for k, v in geo["views"].items()}
    cuts = report["sections"] + report["local_sections"]
    all_cuts = cuts + (report["supplement"] or {}).get("sections", [])
    holes = {b["hole"] for s in all_cuts for b in s["bores"]}
    assert len(holes) == report["sectioned_hole_count"] == report["features"].get("holes", 0)
    assert not report["unsectioned_holes"]
    assert all(s["kind"] in ("section_view", "local_section") for s in all_cuts)
    visibility = report["hidden_lines"]
    original = {c["dxf_handle"] for v in geo["views"].values() for c in v["hidden"]}
    asserts = TestCase()
    assert visibility == meta["hidden_lines"]
    assert visibility["original"] == len(original) == visibility["kept"] + len(visibility["omitted"])
    assert {e.dxf.handle for e in doc.modelspace() if e.dxf.layer in ("HIDDEN", "HIDDEN_REF")} == original
    base = ezdxf.readfile(stage / "base.dxf")
    assert all(base.entitydb[h].dxf.layer == "HIDDEN" for h in original)
    with pymupdf.open(stage / "sheet.pdf") as pdf:
        layers = {e["layer"] for e in pdf[0].get_drawings()}
        assert "hidden_ref" not in layers
        assert ("hidden" in layers) == bool(visibility["kept"])
        if report["sections"]:
            assert {"hatch", "section", "cut"} <= layers
        if report["local_sections"]:
            assert {"hatch", "section", "break"} <= layers

    def check():
        verify_visibility(doc, views, visibility, cuts)

    check()
    if name in ("off", "mounting-plate", "blind", "step", "dense", "twin-slots", "four-rows"):
        assert not visibility["kept"]
    if name in ("cross", "array-slot"):
        assert visibility["kept"] > 0  # Split tangents and the uncut central slot remain readable.
    if name == "off":
        s = cuts[0]
        wall = doc.entitydb[s["bores"][0]["parts"][0]["walls"][1]]
        mark, arrow, _, letter = [doc.entitydb[h] for h in s["cut_marks"][0]]
        for entity, field, invalid in (
            (wall, "start", wall.dxf.start + (0.1, 0, 0)),
            (mark, "end", mark.dxf.end + (0, 0.1, 0)),
            (arrow, "start", arrow.dxf.end + (0, 1, 0)),
            (letter, "text", "Z"),
        ):
            before = entity.dxf.get(field)
            entity.dxf.set(field, invalid)
            with asserts.assertRaises(ValueError):
                check()
            entity.dxf.set(field, before)
        ref = doc.layers.get("HIDDEN_REF")
        ref.on()
        with asserts.assertRaises(ValueError):
            check()
        ref.off()
        check()
    if name == "dense":
        [local] = report["local_sections"]
        close(local["material_area_mm2"], 2 * 1.3 * 12)
        assert len(local["hatches"]) == len(local["breaks"]) == 2
        wave = doc.entitydb[local["breaks"][0]]
        wave.translate(0.1, 0, 0)
        with asserts.assertRaises(ValueError):
            check()
        wave.translate(-0.1, 0, 0)
        check()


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
    if name not in {"two", "overlap"}:
        assert set(report["engines"]) == {"draftwright", "quiddity"}
        assert all(t["ok"] for t in report["engines"].values()), report["engines"]
    items = dims["items"]
    labels = [item["displayed"][0] for item in items]
    assert sorted(labels) == sorted(MODELS[name]), (name, mode, labels, summary["coverage_gaps"])
    assert all(
        re.fullmatch(r"(?:\d+×)?(?:⌴?Ø|[RC])?\d+\.\d{2}(?:°| ↧ \d+\.\d{2}|\(=\d+\.\d{2}\))?", label)
        for label in labels
    )
    assert all(d["verified"] for d in dims["derived"])
    assert len(dims["derived"]) == summary["derived_count"] and summary["unplaced_count"] == 0
    assert len(items) + len(dims["derived"]) == summary["requested_dimensions"]
    assert len(items) == summary["dimension_count"]
    assert summary["sheet_count"] == 1 + int(bool(report["supplement"]))
    assert summary["total_dimension_count"] == len(items) + report["supplement_dimension_count"]
    assert report["by_view"] == dict(Counter(d["view"] for d in items))
    assert summary["gap_count"] == len(report["coverage_gaps"])
    assert summary["leader_crossing_count"] == len(report["leader_crossings"]) == int(name == "tube")
    assert summary["linear_crossing_count"] == len(report["linear_crossings"]) == 0
    assert summary["arrow_obstruction_count"] == len(report["arrow_obstructions"]) == 0
    assert summary["outline_obstruction_count"] == len(report["outline_obstructions"]) == int(name == "bar")
    if name == "bar":
        [hit] = report["outline_obstructions"]
        assert hit["features"] == ["中心线弯曲半径"] and hit["displayed"] == [["R32.00"]]
        assert len(hit["outlines"]) == 1 and any("轮廓穿入箭头" in gap for gap in report["coverage_gaps"])
    clearance = "review_required" if name in ("tube", "bar") else "passed" if items else "not_applicable"
    assert summary["dxf_dimension_clearance_check"] == report["dxf_dimension_clearance_check"] == clearance
    if name == "tube":
        [hit] = report["leader_crossings"]
        assert hit["sheet"] == "sheet" and hit["displayed"] == [["Ø12.00"], ["R32.00"]]
        assert hit["handles"] == [d["dimension_handle"] for d in items if d["feature"] in ("外径", "中心线弯曲半径")]
        assert len(hit["points_paper_mm"]) == 2
        assert any("引线交叉待核" in gap for gap in report["coverage_gaps"])
    state = "projection_only" if not items else "partial" if summary["gap_count"] else "ready_for_review"
    assert summary["draft_state"] == report["draft_state"] == state
    if name not in ("tube", "bar", "two", "overlap", "cross", "half"):
        assert not report["coverage_gaps"], report["coverage_gaps"]
    else:
        assert report["coverage_gaps"], "Keep unresolved surfaces or multiple solids visible."
    dxf = ezdxf.readfile(stage / "sheet.dxf")
    assert dxf.units == 4 and not dxf.audit().has_errors
    check_sections(stage, name, dxf, geo, meta, report)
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
    expected = CUTS.get(name, [])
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
        total = 0.0
        for h in cut["hatches"]:
            rings = [[p[:2] for p in ring.vertices] for ring in dxf.entitydb[h].paths]
            poly = Polygon(rings[0], rings[1:])
            assert poly.is_valid and poly.bounds[1] * meta["scale"] > 45.5
            total += poly.area
        assert math.isclose(total, area, rel_tol=1e-4)
        assert cut["id"].replace("-", "—") in [e.dxf.text for e in m.query("TEXT")]
    if name in ("array-slot", "rotate-slot"):
        close(summary["net_volume_mm3"], 7 * (94 * 46 - 4 * math.pi * 3.5**2 - 18 * 10 - 25 * math.pi))
        split = (
            {"front": 2, "top": 3, "left": 2, "section_A": 1}
            if expected
            else {"front": 3, "top": 3, "left": 2}
        )
        assert report["by_view"] == split, report["by_view"]
        assert sorted(round(d["offset_mm"], 2) for d in dims["derived"]) == [9, 12, 23, 47]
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
            with TestCase().assertRaises(ValueError):
                verify(dxf, diam)
    if name in {"mixed-corners", "inclined-corners", "round"}:
        repeated = next(i for i in items if i.get("count", 1) > 1 and i["kind"] != "angular")
        assert len(set(repeated["sources"])) == repeated["count"]
        if name == "round":
            dxf.entitydb[repeated["arc_handles"][-1]].dxf.radius += 0.01
        else:
            dxf.entitydb[repeated["copies"][-1]["edge_b"]].dxf.end += (0.01, 0, 0)
        with TestCase().assertRaises(ValueError):
            verify(dxf, repeated)
    if name == "twin-slots":
        long = next(i for i in items if i["feature"].endswith(" 槽长"))
        assert len(long["sources"]) == 2 and len(long["copies"]) == 1
        arc = dxf.entitydb[long["copies"][0]["edge_b"]]
        arc.dxf.center += (0.01, 0, 0)
        with TestCase().assertRaises(ValueError):
            verify(dxf, long)
    if name in ("bar", "tube"):
        length = 44 + 16 * math.pi
        close(geo["path"]["length_mm"], length)
        close(geo["path"]["volume_over_area_mm"], length)
        close(summary["net_volume_mm3"], length * math.pi * (16 if name == "bar" else 36 - 4.5**2))
    if name in {"two", "overlap"}:
        assert summary["net_volume_mm3"] is None and summary["solid_count"] == 2
        pair = report["assembly"]["pairs"][0]
        assert pair["result"] == ("apart" if name == "two" else "overlap")
        if name == "overlap":
            close(pair["volume_mm3"], 200)
    if name == "half":
        assert all(i["rounding_tie"] for i in items) and len(report["coverage_gaps"]) == 3
    if name == "shift-slot":
        assert sorted(round(d["offset_mm"], 2) for d in dims["derived"]) == [9, 23]
    if name == "mounting-plate":
        check_compact(dxf, dims)
    if name == "cross":
        [shared] = dims["derived"]
        assert shared["links"] and shared["formula"].endswith("30.00")
        assert {sec["parent"] for sec in sections} == {"front", "top"}
        proof = items[labels.index("Ø6.00")]["through_wall_check"]
        assert not proof["dimensioned_depth"] and len(proof["cylinder_faces"]) == 2
        assert not any("孔深" in d["feature"] for d in items)
        assert len(items[labels.index("18.00")]["axes"][0]["tangents"]) == 3
        close(proof["axial_span_mm"], 18 - math.sqrt(27))
        located = items[labels.index("18.00")]
        last = dxf.entitydb[located["axes"][0]["tangents"][-1]]
        last.dxf.start += (0.25, 0.25, 0)
        with TestCase().assertRaises(ValueError):
            verify(dxf, located)
    supplement = {}
    if name == "four-rows":
        from render_sheet import render_sheet

        page = report["supplement"]
        assert page["section_count"] == page["dimension_count"] == 2
        assert [sec["id"] for sec in page["sections"]] == ["C-C", "D-D"]
        close(page["print_scale"], 1)
        detail = read(stage / "supplement_dimensions.json")
        assert detail["source_sha256"] == before
        dxf2 = ezdxf.readfile(stage / "supplement.dxf")
        assert dxf2.units == 4 and not dxf2.audit().has_errors
        assert {e.dxf.handle for e in dxf2.modelspace().query("DIMENSION")} == set(page["verified_handles"])
        assert read(stage / "supplement_render.json")["pdf_frame_verified"]
        render_sheet(
            stage / "supplement.dxf",
            stage / "replay.pdf",
            stage / "replay.png",
            *meta["paper_mm"],
            page["print_scale"],
            meta["frame_mm"],
        )
        assert sha(stage / "replay.png") == sha(stage / "supplement.png")
        assert sha(stage / "supplement.dxf") == read(stage / "supplement_data.json")["sheet_sha256"]
        for dim, sec, dia in zip(detail["items"], page["sections"], (12, 8), strict=True):
            verify(dxf2, dim)
            assert dim["true_diameter"] and dim["displayed"] == [f"Ø{dia:.2f}"]
            assert dim["displayed"][0] not in labels
            close(sec["material_area_mm2"], (128 - dia) * 8)
        supplement = {"supplement_labels": [d["displayed"][0] for d in detail["items"]]}
    else:
        assert report["supplement"] is None and not list(stage.glob("supplement*"))
    return {
        **supplement,
        "case": name,
        "mode": mode,
        "views": report["by_view"],
        "labels": labels,
        "cut_area_mm2": expected,
        "coverage_gaps": summary["coverage_gaps"],
    }


def check_compact(doc, dims):
    from annotation import verify
    from compact import verify_derived

    items, derived = dims["items"], dims["derived"]
    assert len(items) == 11 and len(derived) == 5
    assert all(115 < i["paper_at_mm"][1] < 150 for i in items if i["view"] == "section_A")
    assert all(95 < i["paper_at_mm"][1] < 109 for i in items if i["view"] == "section_B")
    # Each negative test tampers with a secondary witness, without changing the measured span.
    pitch = next(i for i in items if i.get("pitch"))
    circle = doc.entitydb[pitch["pitch"]["circles"][1][1]]
    circle.dxf.center += (0.01, 0, 0)
    with TestCase().assertRaises(ValueError):
        verify(doc, pitch)
    circle.dxf.center -= (0.01, 0, 0)
    verify(doc, pitch)
    seat = next(i for i in items if i.get("counterbore"))
    with TestCase().assertRaises(ValueError):
        verify(doc, {**seat, "depth_mm": seat["depth_mm"] + 0.01})
    axis = doc.entitydb[derived[0]["centerline"]]
    axis.dxf.start += (0.01, 0.01, 0)
    with TestCase().assertRaises(ValueError):
        verify_derived(doc, items, derived)
    axis.dxf.start -= (0.01, 0.01, 0)
    verify_derived(doc, items, derived)


def check_guards():
    """Short adversarial checks outside the full-sheet fixture count."""
    from cut_regions import material, plane_regions, verify_hatches
    from ezdxf.math import Vec2, Vec3
    from hlr_curves import join_visible
    from interference import bounds, pair
    from section_visibility import uncovered
    from test_models import box as block
    from test_models import cut, cylinder

    a, b = Vec2(), Vec2(10, 0)
    assert not uncovered(a, b, [(a, Vec2(6, 0)), (b, Vec2(5, 0))])
    assert uncovered(a, b, [(Vec2(5, -1), Vec2(5, 1))]) == [(a, b)]
    assert uncovered(a, b, [(Vec2(0, 0.01), Vec2(10, 0.01))]) == [(a, b)]
    assert uncovered(a, b, [(a, Vec2(6, 0))]) == [(Vec2(6, 0), b)]

    def arc(a, b):
        return {"type": "arc", "center": [0, 0], "radius": 8, "start_angle": a, "end_angle": b}

    assert join_visible([arc(270, 90), arc(90, 270)])[0]["type"] == "circle"
    for arcs in ([arc(0, 180)], [arc(0, 180), arc(170, 350)], [arc(0, 90), arc(91, 360)]):
        assert join_visible(arcs) == arcs

    part = cut(block(20, 20, 10), cylinder(10, 10, -1, 4, 12))
    frame = (Vec3(10, 10, 5), Vec3(1, 0, 0), Vec3(0, 1, 0))
    regions = plane_regions(part, *frame, 50, strict=True)
    assert len(regions) == 1 and len(regions[0].voids) == 1
    close(regions[0].area, 400 - math.pi * 16)
    assert plane_regions(part, *frame, 6) == []  # A clipped loop cannot become a section.
    doc = ezdxf.new("R2018")
    keys, lines, _ = material(doc.modelspace(), regions, Vec2(), 1)
    assert len(lines) == 4  # Never use chords of the circular boundary as walls.
    evidence = [{"regions": [regions[0].report()], "hatches": keys}]
    stream = StringIO()
    doc.write(stream)
    stream.seek(0)
    reopened = ezdxf.read(stream)
    verify_hatches(reopened, evidence, doc)
    hatch = reopened.entitydb[keys[0]]
    hatch.translate(1, 0, 0)
    with TestCase().assertRaises(ValueError):
        verify_hatches(reopened, evidence, doc)
    hatch.translate(-1, 0, 0)
    hatch.paths.paths.pop()
    with TestCase().assertRaises(ValueError):
        verify_hatches(reopened, evidence, doc)

    one, two = block(10, 10, 10), block(10, 10, 10, (10, 0, 0))
    assert pair(one, two, bounds(one), bounds(two))["result"] == "near"


def check_timeout(root):
    from automatic import auto_job

    run = subprocess.run

    def slow_planner(args, **kwargs):
        if Path(args[0]).stem == "draftwright":
            raise subprocess.TimeoutExpired(args, kwargs["timeout"])
        return run(args, **kwargs)

    stage = root / "timeout"
    stage.mkdir()
    with patch("recognition.subprocess.run", slow_planner):
        result = auto_job({"source": root / "models/off.step", "mode": "professional"}, stage)
    report = read(stage / "review.json")
    assert result["draft_state"] == "partial" and result["manual_review_required"]
    assert report["engines"]["quiddity"]["ok"] and not report["engines"]["draftwright"]["ok"]
    [notice] = report["coverage_gaps"]
    assert notice in result["warnings"] and "draftwright" in notice and "超时" in notice
    assert sha(stage / "sheet.png") == sha(root / "professional-off/sheet.png")


def compare_baseline(before, after):
    """Compare the same STEP bytes: the title block includes the model hash."""
    from PIL import Image

    cases = read(after / "regression.json")
    baseline = read(before / "regression.json")
    # The old tube DXF already had this pair. Only its new disclosure is expected.
    legacy = "leader_crossings" not in read(before / "professional-tube/review.json")
    if legacy:
        [tube] = [c for c in baseline if c["case"] == "tube"]
        outer, bend = [d["dimension_handle"] for d in read(before / "professional-tube/dimensions.json")["items"]
                       if d["feature"] in ("外径", "中心线弯曲半径")]
        finding = f"sheet.dxf 引线交叉待核 外径 Ø12.00 [{outer}] / 中心线弯曲半径 R32.00 [{bend}]"
        tube["coverage_gaps"].append(finding)
    old_tips = "outline_obstructions" not in read(before / "professional-bar/review.json")
    if old_tips:
        from placement import VisibleInk, geometry

        [bar] = [c for c in baseline if c["case"] == "bar"]
        folder = before / "professional-bar"
        [item] = [d for d in read(folder / "dimensions.json")["items"] if d["feature"] == "中心线弯曲半径"]
        bend = item["dimension_handle"]
        doc = ezdxf.readfile(folder / "sheet.dxf")
        scale = read(folder / "sheet_data.json")["scale"]
        [edge] = VisibleInk(doc, scale).hits(geometry(doc.entitydb[bend], scale)[-1], item)
        contact = f"sheet.dxf 轮廓穿入箭头 [{edge}]待核 中心线弯曲半径 R32.00 [{bend}]"
        bar["coverage_gaps"].append(contact)
    assert cases and baseline == cases
    # A missing baseline case must not silently disappear from the comparison.
    folders = {p.parent.name for p in after.glob("*/review.json")} - {"timeout"}
    assert len(folders) == len(cases)
    assert folders == {p.parent.name for p in before.glob("*/review.json")} - {"timeout"}
    totals = [Counter(), Counter()]
    for name in sorted(folders):
        old, new = before / name, after / name
        assert {p.name for p in old.iterdir()} == {p.name for p in new.iterdir()}, old
        for p in old.iterdir():
            q = new / p.name
            if p.name.startswith("replay."):
                continue
            for counter, path in zip(totals, (p, q), strict=True):
                counter[path.suffix] += path.stat().st_size
            if p.name.endswith("dimensions.json"):
                assert p.read_bytes() == q.read_bytes(), p
            elif p.name in ("geometry.json", "review.json", "render.json", "supplement_render.json"):
                a, b = read(p), read(q)
                for data in (a, b):
                    data.pop("files_sha256", None)  # Checked against each run's files in check().
                if p.name == "review.json" and "sheet_count" not in a:
                    assert b.pop("sheet_count") == 1 + int(bool(a["supplement"]))
                    assert b.pop("total_dimension_count") == a["dimension_count"] + a["supplement_dimension_count"]
                if legacy and p.name == "review.json":
                    if name == "professional-tube":
                        a["gap_count"] += 1
                        a["coverage_gaps"].append(finding)
                        a["dxf_dimension_clearance_check"] = "review_required"
                    elif not a["dimension_count"]:
                        a["dxf_dimension_clearance_check"] = "not_applicable"
                    # Explicitly asserted against the reopened fixture in check().
                    b.pop("leader_crossings")
                    b.pop("leader_crossing_count")
                    assert b.pop("linear_crossings") == [] and b.pop("linear_crossing_count") == 0
                    assert b.pop("arrow_obstructions") == [] and b.pop("arrow_obstruction_count") == 0
                if old_tips and p.name == "review.json":
                    if name == "professional-bar":
                        a["gap_count"] += 1
                        a["coverage_gaps"].append(contact)
                        a["dxf_dimension_clearance_check"] = "review_required"
                    assert len(b.pop("outline_obstructions")) == b.pop("outline_obstruction_count") == int(
                        name == "professional-bar"
                    )
                assert a == b, p
            elif p.suffix == ".png":
                with Image.open(p) as a, Image.open(q) as b:
                    assert a.info.get("dpi") == b.info.get("dpi") and a.size == b.size, p
                    assert a.convert("RGB").tobytes() == b.convert("RGB").tobytes(), p
            elif p.suffix == ".pdf":
                with pymupdf.open(p) as a, pymupdf.open(q) as b:
                    assert len(a) == len(b) == 1 and a[0].rect == b[0].rect, p
                    assert a[0].read_contents() == b[0].read_contents(), p
    print("Baseline / candidate bytes:", *map(dict, totals))


def main():
    if not __debug__:
        raise RuntimeError("运行回归测试时请去掉 -O。")
    parser = argparse.ArgumentParser(description="新建合成测试集并验证投影、尺寸、断面与回读")
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--baseline", type=Path, help="复用既有回归目录的 STEP 并逐图比较尺寸、像素和 PDF 绘图指令")
    args = parser.parse_args()
    root = args.workspace.resolve()
    root.mkdir(parents=True, exist_ok=False)
    check_guards()
    if args.baseline:
        (root / "models").mkdir()
        for name in MODELS:
            shutil.copyfile(args.baseline / "models" / f"{name}.step", root / "models" / f"{name}.step")
    else:
        build(root / "models")
    cases = []
    for mode, names in (
        ("professional", MODELS),
        (
            "quote",
            [
                "mounting-plate",
                "fractional",
                "array-slot",
                "rotate-slot",
                "off",
                "blind",
                "blind-bush",
                "step",
            ],
        ),
    ):
        for name in names:
            result = check(root / "models" / (name + ".step"), root / (mode + "-" + name), mode)
            cases.append(result)
            print(mode, name, "OK", result["views"], flush=True)
    check_timeout(root)
    fixed = check(
        root / "models" / "off.step", root / "fixed-top", "professional", front=(0, -1, 0), right=(1, 0, 0)
    )
    assert read(root / "fixed-top" / "review.json")["section"]["parent"] == "top"
    cases.append({**fixed, "case": "specified-top"})
    (root / "regression.json").write_text(
        json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if args.baseline:
        compare_baseline(args.baseline, root)
    print(f"{len(cases)} cases passed")


if __name__ == "__main__":
    main()
