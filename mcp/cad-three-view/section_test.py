"""Additional STEP-to-sheet tests for local sections and drawing conventions."""

import argparse
import math
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import ezdxf
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import verify
from automatic import auto_job
from project_step import read_step
from recognition import face_info
from regression_test import check_sections, close, read, sha
from test_models import box, cut, cylinder, flange, rotate, save
from thread_views import drawing_shape, has_side_view, verify_threads


def draft(root, name, shape):
    source = root / (name + ".step")
    save(shape, source)
    path = root / name
    path.mkdir()
    before = sha(source)
    summary = auto_job({"source": source, "mode": "professional"}, path)
    report, geo, meta = [read(path / f"{f}.json") for f in ("review", "geometry", "sheet_data")]
    assert report["source_sha256"] == before == sha(source)
    assert summary["manual_review_required"] and summary["status"] == "review_required"
    assert not report["unplaced_count"], report["coverage_gaps"]
    assert all(sha(path / k) == v for k, v in report["files_sha256"].items())
    doc = ezdxf.readfile(path / "sheet.dxf")
    check_sections(path, name, doc, geo, meta, report)
    labels = []
    for key in ["sheet", "supplement"] if report["supplement"] else ["sheet"]:
        prefix = "" if key == "sheet" else key + "_"
        sheet = doc if key == "sheet" else ezdxf.readfile(path / "supplement.dxf")
        assert sheet.units == 4 and not sheet.audit().has_errors
        for dim in read(path / f"{prefix}dimensions.json")["items"]:
            verify(sheet, dim)
            labels.extend(dim["displayed"])
        with pymupdf.open(path / f"{key}.pdf") as pdf:
            assert len(pdf) == 1 and abs(pdf[0].rect.width * 25.4 / 72 - 420) < 0.001
            assert "hidden_ref" not in {e["layer"] for e in pdf[0].get_drawings()}
    print(name, "OK", report["sectioned_hole_count"], "holes", len(labels), "dimensions", flush=True)
    return path, report, doc, sorted(labels)


def dense_bores(blind):
    part = box(60, 36, 12)
    for x, y in [(10, 10), (17, 16), (21, 23)]:
        part = cut(part, cylinder(x, y, 5 if blind else -1, 2, 14))
        if not blind:
            part = cut(part, cylinder(x, y, 9, 3, 4))
    return part


def check_local(root):
    # The full-width cut may be invalid while the material around the hole is sound.
    with patch("section_choice.plane_regions", return_value=[]):
        shape = cut(box(60, 36, 12), cylinder(14, 8, -1, 3, 14))
        path, only, _, _ = draft(root, "local-only", shape)
    assert not only["sections"] and len(only["local_sections"]) == 1
    assert not only["hidden_line_count"] and not only["supplement"]
    [diameter] = [i for i in read(path / "dimensions.json")["items"] if i.get("true_diameter")]
    assert {diameter["edge_a"], diameter["edge_b"]} <= set(only["local_sections"][0]["outline"])

    _, report, doc, labels = draft(root, "dense-blind", dense_bores(True))
    [local] = report["local_sections"]
    assert len(local["breaks"]) == len(local["hatches"]) == 1
    assert doc.layers.get("BREAK").dxf.lineweight == 25
    close(local["material_area_mm2"], (4 + 2 * 1.3) * (7 + 1.35) - 4 * 7)
    assert "3×Ø4.00 ↧ 7.00" in labels and not report["hidden_lines"]["kept"]

    # The three counterbores leave no room for a wave in the remaining web.
    # A page with a real section but no new dimensions must still be delivered.
    path, report, _, labels = draft(root, "dense-cbore", dense_bores(False))
    assert report["supplement_section_count"] == 1 and report["supplement_dimension_count"] == 0
    assert not report["local_sections"] and (path / "supplement.png").is_file()
    assert "3×Ø4.00" in labels and "3×⌴Ø6.00 ↧ 3.00" in labels
    assert not report["hidden_lines"]["kept"] and not report["coverage_gaps"]
    for s in report["sections"] + report["supplement"]["sections"]:
        close(s["material_area_mm2"], 60 * 12 - 4 * 9 - 6 * 3)
        assert len(s["bores"][0]["parts"]) == 2


def check_thread(root):
    shape = flange(True)
    path, report, doc, labels = draft(root, "thread", shape)
    assert report["sectioned_hole_count"] == 5 and not report["hidden_lines"]["kept"]
    assert {"4×Ø4.00", "Ø16.00", "⌴Ø22.00 ↧ 4.00"} <= set(labels)
    assert not any("M" in text for text in labels)
    assert report["draft_state"] == "partial" and any("螺纹代号" in g for g in report["coverage_gaps"])
    [thread] = report["thread_conventions"]
    close(thread["crest_radius_mm"], 22)
    close(thread["root_radius_mm"], 21.2)
    assert abs(thread["pitch_mm"] - 1.5) < 1e-5
    # Hatch extends to the crest. Net volume must still include the real cut teeth.
    close(report["section"]["material_area_mm2"], 60 * 6 + 46 * 15 + 44 * 13 - 16 * 30 - 22 * 4)
    source, _, volumes = read_step(root / "thread.step")
    close(report["net_volume_mm3"], volumes[0]["volume_mm3"])
    marks = report["thread_marks"]
    [end] = [m for m in marks if "crest" in m]
    assert end["view"] == "front"
    for view in ("top", "left", "section_A"):
        assert sum(m["view"] == view and m.get("layer") == "THREAD" for m in marks) == 2
    arc = doc.entitydb[end["handle"]]
    close((arc.dxf.end_angle - arc.dxf.start_angle) % 360, 270)
    arc.dxf.end_angle += 5
    with TestCase().assertRaises(ValueError):
        verify_threads(doc, marks)
    rows = read(path / "quiddity.json")["data"]["records"]
    row = next(r for r in rows if r["family"] == "modelled_threads")
    faces = list(face_info(source))
    assert not has_side_view({"front": read(path / "geometry.json")["views"]["front"]}, thread)
    for key, value in (
        ("pitch", 1.3), ("hand", "left"), ("minor_diameter", 42.6), ("start", 22),
        ("major_diameter", 44.004), ("crest_faces", []), ("crest_faces", row["parameters"]["root_faces"]),
    ):
        wrong = {**row, "parameters": {**row["parameters"], key: value}}
        display, threads = drawing_shape(source, faces, [wrong], volumes[0]["volume_mm3"])
        assert not threads and display is source
    _, rotated, _, other = draft(root, "thread-turned", rotate(shape))
    close(rotated["net_volume_mm3"], report["net_volume_mm3"])
    assert rotated["thread_count"] == 1 and other == labels
    _, rings, _, _ = draft(root, "rings", flange(False))
    assert not rings["thread_conventions"] and not rings["thread_marks"]
    close(rings["section"]["material_area_mm2"], 1054 - 6 * 2 * 0.8)


def check_bolt_pattern(root):
    for count in (6, 8):
        shape = flange(True, count)
        source = root / f"before-rotation-{count}.step"
        save(shape, source)
        _, _, volumes = read_step(source)
        path, report, sheet, labels = draft(root, f"bolts-{count}", rotate(shape))
        close(report["net_volume_mm3"], volumes[0]["volume_mm3"])
        assert report["thread_count"] == 1 and report["sectioned_hole_count"] == count + 1
        assert not report["hidden_line_count"] and report["supplement_section_count"] >= 2
        # The pitch circle and EQS specify both offsets. Read each actual hole
        # back from the end view, including the pattern's angular orientation.
        assert {"Ø16.00", "⌴Ø22.00 ↧ 4.00", "Ø52.00", f"{count}×Ø3.00 EQS"} <= set(labels)
        dims = read(path / "dimensions.json")["items"] + read(path / "supplement_dimensions.json")["items"]
        [pcd] = [d for d in dims if d["feature"].endswith("孔组分布圆")]
        [bore] = [d for d in dims if d["feature"].endswith("孔径") and abs(d["measured_mm"] - 3) < 1e-6]
        assert bore["equally_spaced"] and bore["count"] == count
        holes = {
            b["hole"] for s in report["sections"] + report["supplement"]["sections"] for b in s["bores"]
            if any(abs(p["diameter_mm"] - 3) < 1e-6 for p in b["parts"])
        }
        assert len(holes) == count and holes == set(bore["sources"]) == set(pcd["sources"])
        proof = pcd["bolt_circle"]
        datum = sheet.entitydb[proof["datum"]].dxf
        close(datum.radius, 30)
        close(pcd["measured_mm"], 52)
        members = [sheet.entitydb[h].dxf for h in proof["members"]]
        assert len(members) == count
        offsets = [c.center - datum.center for c in members]
        for i, member in enumerate(members):
            close(member.radius, 1.5)
            angle = i * math.tau / count
            close(min(math.hypot(v.x - 26 * math.cos(angle), v.y - 26 * math.sin(angle)) for v in offsets), 0)
        if count == 6:
            # Recover the former 7.48 edge offset independently of display rounding.
            close(datum.radius - max(v.y for v in offsets), 30 - 13 * math.sqrt(3))
            rear = report["supplement"]["thread_marks"]
            assert sum(m["view"] == "section_C" and m.get("layer") == "THREAD" for m in rear) == 2
        else:
            step = next(
                s for s in report["supplement"]["sections"] if any(len(b["parts"]) == 2 for b in s["bores"])
            )
            doc = ezdxf.readfile(path / "supplement.dxf")
            ys = [
                v[1] * step["scale"]
                for h in step["hatches"]
                for p in doc.entitydb[h].paths
                for v in p.vertices
            ]
            dims = read(path / "supplement_dimensions.json")["items"]
            for dim in dims:
                y = dim["paper_at_mm"][1]
                assert y > max(ys) if dim.get("counterbore") else y < min(ys)


def check_vertical(root):
    # The fallback must locate an entire column even when horizontal cuts fail.
    shape = box(60, 36, 12)
    for y in (6, 18, 30):
        shape = cut(shape, cylinder(14, y, -1, 3, 14))
    with (
        patch("section_choice.plane_regions", return_value=[]),
        patch("automatic.local_sections", return_value=[]),
    ):
        path, report, _, labels = draft(root, "vertical", shape)
    [s] = report["supplement"]["sections"]
    assert not report["sections"] and s["vertical"] and len(s["bores"]) == 3
    assert labels.count("3×Ø6.00") == 1 and report["supplement_dimension_count"] == 1
    [diameter] = read(path / "supplement_dimensions.json")["items"]
    assert diameter["kind"] == "vertical" and diameter["true_diameter"]
    doc = ezdxf.readfile(path / "supplement.dxf")
    for mark, shaft, tip, label in s["cut_marks"]:
        line, arrow = doc.entitydb[mark].dxf, doc.entitydb[shaft].dxf
        close(line.start.x, line.end.x)
        close(arrow.end.x, line.start.x)
        assert arrow.end.x > arrow.start.x and doc.entitydb[label].dxf.text == "A"


def check_unproven(root):
    name = "unproven"
    source = root / (name + ".step")
    save(cut(box(60, 36, 12), cylinder(14, 8, -1, 3, 14)), source)
    path = root / name
    path.mkdir()
    with (
        patch("section_choice.plane_regions", return_value=[]),
        patch("sections.plane_regions", return_value=[]),
        patch("local_sections.plane_regions", return_value=[]),
    ):
        summary = auto_job({"source": source, "mode": "professional"}, path)
    assert summary["draft_state"] == "partial" and len(summary["unsectioned_holes"]) == 1
    report = read(path / "review.json")
    assert report["hidden_lines"]["kept"] >= 4 and not report["sections"]
    assert not any("holes/" in why for why in report["hidden_lines"]["omitted"].values())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("运行测试时请去掉 -O。")
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    folder = parser.parse_args().workspace.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    check_local(folder)
    check_thread(folder)
    check_bolt_pattern(folder)
    check_vertical(folder)
    check_unproven(folder)
    print("10 section cases passed")
