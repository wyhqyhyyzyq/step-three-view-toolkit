"""End-to-end automatic draft, kept separate from the existing manual jobs."""

from collections import Counter
from pathlib import Path

import ezdxf
from annotation import verify
from job import (
    FRAME,
    NATIVE_REVIEW,
    PAPER,
    digest,
    make_sheet,
    print_check,
    read,
    write,
)
from placement import Layout
from project_step import project, read_step
from recognition import advise, choose_views, face_info, round_path, volume_check
from sections import supplement
from selection import Selection, View


def auto_job(req, stage):
    source = Path(req["source"])
    sha = digest(source)
    loaded = read_step(source)
    shape, units, volumes = loaded
    volume_check(shape, volumes)
    faces = list(face_info(shape))
    single = len(volumes) == 1
    path = round_path(faces, volumes[0]["volume_mm3"]) if single else None
    tools = advise(source, sha, stage) if single else {}
    for name, info in tools.items():
        write(stage / (name + ".json"), info)
    features = tools.get("quiddity", {}).get("data", {})
    proposal = tools.get("draftwright", {}).get("data", {})
    rows = features.get("records", [])
    records = [r for r in rows if r.get("evidence_status") == "verified"]
    dirs, choice = choose_views(faces, records, req, path)
    project(source, stage, dirs, loaded=loaded)
    geo = read(stage / "geometry.json")
    geo.update(path=path, choice=choice)
    write(stage / "geometry.json", geo)
    holes = [r for r in records if r["family"] == "holes"]
    axial = choice["method"] == "coaxial"
    section_needed = any(p["bottom"] != "through" or p.get("cbore") for p in (r["parameters"] for r in holes))
    section_planned = not path and (section_needed or (req["mode"] == "professional" and bool(holes)))
    meta = make_sheet(stage, geo, auto=True, section=section_planned)
    (stage / "sheet.dxf").rename(stage / "base.dxf")
    doc = ezdxf.readfile(stage / "base.dxf")
    scale = meta["scale"]
    views = {k: View(doc, v, k, meta) for k, v in geo["views"].items()}
    select = Selection(doc, views, proposal)
    gaps = select.gaps
    if not single:
        gaps.append("多实体需先拆件及核查重叠，仅输出整组投影。")
    else:
        for name, info in tools.items():
            if "error" in info:
                gaps.append(name + " 未能核实输出，见对应记录")
        if len(rows) != len(records):
            gaps.append("未证实的特征 " + ", ".join(r["id"] for r in rows if r not in records))
        unclassified = [
            i for i, f in enumerate(features.get("face_accounting", [])) if f["group"] == "unexplained"
        ]
        if unclassified:
            gaps.append(f"识别器有 {len(unclassified)} 个未解释曲面")
        if any(v["relative_delta"] > 1e-7 for v in volumes):
            gaps.append("两档体积积分差异需复查")
        select.select(records, axial, path, section_planned)
    sections = []
    if single and section_planned:
        sections = supplement(select, shape, faces, axial, holes)
        if not sections:
            gaps.append("本次未取得可用的轴向断面，孔深和内部结构需补核")
    if sections and any(i["kind"] == "diameter" for i in select.items):
        raise ValueError("有断面时禁止在圆视图重复标直径。")
    limits = {k: v.bounds for k, v in views.items()}
    layout = Layout(doc, scale, limits)
    items = []

    def order(spec):
        kind = spec["kind"]
        if kind in ("diameter", "radius"):
            return 3, 0
        if kind == "angular":
            return -1, 0
        return (2 if "外形" in spec["feature"] else 0), spec["expected_mm"]

    for spec in sorted(select.items, key=order):
        item = layout.place(doc, spec)
        if item is None:
            gaps.append(spec["feature"] + " 未能无冲突排布")
        else:
            items.append(item)
    doc.saveas(stage / "sheet.dxf")
    reopened = ezdxf.readfile(stage / "sheet.dxf")
    if reopened.units != 4 or reopened.audit().has_errors:
        raise ValueError("DXF 回读单位或图元异常。")
    for item in items:
        verify(reopened, item)
    Layout(reopened, scale, limits).check_saved(reopened, items)
    meta["base_sha256"] = meta["sheet_sha256"]
    meta["sheet_sha256"] = digest(stage / "sheet.dxf")
    if meta["base_sha256"] != digest(stage / "base.dxf"):
        raise ValueError("投影底图在标注过程中发生变化。")
    write(stage / "sheet_data.json", meta)
    write(stage / "dimensions.json", {"source_sha256": sha, "items": items})
    rendered = print_check(stage / "sheet.dxf", stage, PAPER, scale, FRAME)
    if len(rendered["dxf_dimensions"]) != len(items):
        raise ValueError("渲染与可编辑标注数量不符。")
    if digest(source) != sha or geo["sha256"] != sha:
        raise ValueError("运行期间源文件发生变化，结果作废。")
    by_view = dict(Counter(i["view"] for i in items))
    summary = {
        "source": source.name,
        "source_sha256": sha,
        "mode": req["mode"],
        "solid_count": len(volumes),
        "source_length_units": units,
        "net_volume_mm3": geo["net_volume_mm3"],
        "first_angle": True,
        "print_scale": scale,
        "paper_mm": PAPER,
        "dimension_count": len(items),
        "by_view": by_view,
        "section_count": len(sections),
        "requested_dimensions": len(select.items),
        "coverage_gaps": gaps,
        "status": "review_required",
        "manual_review_required": True,
        "warnings": [NATIVE_REVIEW],
    }
    if not single:
        summary["warnings"].append(geo["warnings"][-1])
    report = {
        **summary,
        "engines": {
            name: {"version": info["version"], "ok": "error" not in info} for name, info in tools.items()
        },
        "section": sections[0] if sections else None,
        "sections": sections,
        "view_choice": choice,
        "features": dict(Counter(r["family"] for r in records)),
        "planning_problems": [x["code"] for x in proposal.get("problems", [])],
        "unmatched_plan": [d["id"] for d in proposal.get("dimensions", []) if d["id"] not in select.matched],
        "verified_handles": [d["dimension_handle"] for d in items],
        "manual_approval": False,
        "dxf_dimension_clearance_check": "passed",
        "model_association_verified": False,
        "files_sha256": {p.name: digest(p) for p in stage.iterdir() if p.is_file()},
    }
    write(stage / "review.json", report)
    return summary
