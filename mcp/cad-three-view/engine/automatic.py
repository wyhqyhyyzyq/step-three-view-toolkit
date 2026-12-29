"""End-to-end automatic draft, kept separate from the existing manual jobs."""

from collections import Counter
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import ezdxf
import gear_drawing
import gear_geometry
from annotation import verify
from compact import aligned_plan, connect_centers, symmetry_plan, verify_derived
from cut_regions import verify_hatches
from ezdxf.math import Vec3
from interference import inspect_assembly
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
from machining import unresolved_levels
from placement import Layout
from pocket_sections import add_pocket_cuts, annotate_recesses, rectangular_pockets
from project_step import project, read_step
from recognition import advise, choose_views, face_info, round_path, volume_check
from sections import draw_sections, plan_sections
from selection import Selection, View, alternatives, hole_center
from witness_choices import axial_planes, check_curve_spans


def input_checks(features, volumes, shape, gaps):
    if len(volumes) > 1:
        assembly = inspect_assembly(shape)
        gaps.append("多实体需先拆件及核查重叠，仅输出整组投影。")
        if not assembly["checked"]:
            gaps.append(assembly["reason"])
        elif any(k in assembly["counts"] for k in ("overlap", "check")):
            gaps.append("存在干涉或未确证的实体对，详见 review.json 的 assembly。")
        return assembly
    unverified = [r["id"] for r in features.get("records", []) if r.get("evidence_status") != "verified"]
    if unverified:
        gaps.append("未证实的特征 " + ", ".join(unverified))
    count = sum(f["group"] == "unexplained" for f in features.get("face_accounting", []))
    if count:
        gaps.append(f"识别器有 {count} 个未解释曲面")
    if any(v["relative_delta"] > 1e-7 for v in volumes):
        gaps.append("两档体积积分差异需复查")
    return None


def place_dimensions(select, layout, plan):
    derived = []
    doc, views = select.doc, select.views
    items = []
    layout.demand = Counter((s["view"], s["kind"]) for s in select.items if s["feature"] not in plan)

    def order(spec):
        if spec["feature"] in plan:
            return 4, 0
        kind = spec["kind"]
        if spec.get("outer_lane") and spec["view"].startswith("section_"):
            return -3, -spec["expected_mm"]
        if spec["feature"].startswith("外形 ") or spec["feature"] == "端面总长":
            if len(select.items) - len(plan) > 10:
                spec["outer_lane"] = True
            return -3, -spec["expected_mm"]
        if spec.get("true_diameter"):
            return -2, -spec.get("count", 1)
        if spec.get("slot_ends"):
            return 1, 0
        if spec.get("chamfer_edges"):
            return 2, 0
        if kind in ("diameter", "radius"):
            return 3, 0
        if kind == "angular":
            return -1, 0
        return 0, spec["expected_mm"]

    for spec in sorted(select.items, key=order):
        original = spec.pop("_original", None)
        rule = plan.get(spec["feature"])
        if rule and set(rule["depends"]) <= {placed["feature"] for placed in items}:
            reference = {**spec, **(original or {})}
            reference.pop("axes", None)
            derived.append({**rule, "reference": reference})
            continue
        item = layout.place(doc, spec)
        if item is None and original:
            direct = {**spec, **original}
            direct.pop("axes")
            item = layout.place(doc, direct)
        if item is None:
            for choice_spec in alternatives(spec, views):
                item = layout.place(doc, choice_spec)
                if item is not None:
                    break
        if item is None:
            select.gaps.append(spec["feature"] + " 未能无冲突排布")
        else:
            items.append(item)
    return items, derived


def bore_dimension(item):
    return item["kind"] == "diameter" and not item.get("bolt_circle")


def save_draft(select, meta, sections, stage, volume=None):
    doc, scale = select.doc, meta["scale"]
    if sections and any(bore_dimension(i) and not i.get("unsectioned") for i in select.items):
        raise ValueError("有断面时禁止在圆视图重复标直径。")
    limits = {k: v.bounds for k, v in select.views.items()}
    connect_centers(select)
    plan = symmetry_plan(select, volume) if volume else {}
    if volume:
        plan.update(aligned_plan(select, plan))
    layout = Layout(doc, scale, limits)
    items, derived = place_dimensions(select, layout, plan)
    doc.saveas(stage / "sheet.dxf")
    reopened = ezdxf.readfile(stage / "sheet.dxf")
    if reopened.units != 4 or reopened.audit().has_errors:
        raise ValueError("DXF 回读单位或图元异常。")
    verify_hatches(reopened, sections, doc)
    if meta.get("gear"):
        gear_drawing.verify_gear(reopened, meta["gear"])
    for item in items:
        verify(reopened, item)
        if item.get("rounding_tie"):
            select.gaps.append(f"{item['feature']} 原值处于两位小数舍入边界，复核显示值")
    verify_derived(reopened, items, derived)
    Layout(reopened, scale, limits).check_saved(reopened, items)
    meta["base_sha256"] = meta["sheet_sha256"]
    meta["sheet_sha256"] = digest(stage / "sheet.dxf")
    if meta["base_sha256"] != digest(stage / "base.dxf"):
        raise ValueError("投影底图在标注过程中发生变化。")
    write(stage / "sheet_data.json", meta)
    write(
        stage / "dimensions.json",
        {"source_sha256": meta["source_sha256"], "items": items, "derived": derived},
    )
    rendered = print_check(stage / "sheet.dxf", stage, PAPER, scale, FRAME)
    if len(rendered["dxf_dimensions"]) != len(items):
        raise ValueError("渲染与可编辑标注数量不符。")
    return items, len(derived)


def extra_sheet(select, stage, cuts, pending, faces, start, holes, pockets, marked):
    """One extra sheet for the remaining bores, independently scaled from the same projection."""
    parent = cuts[0].parent
    remaining = pending.copy()
    with TemporaryDirectory(dir=stage) as tmp:
        folder = Path(tmp)
        meta = make_sheet(folder, read(stage / "geometry.json"), auto=True, cuts=cuts, source_dir=stage)
        (folder / "sheet.dxf").rename(folder / "base.dxf")
        doc = ezdxf.readfile(folder / "base.dxf")
        view = View(doc, parent.geo, parent.name, meta)
        extra = Selection(doc, {view.name: view}, {"dimensions": select.proposals})
        for group in select.hole_groups:
            for row, v, _, _ in group:
                if v is parent:
                    p = row["parameters"]
                    hole_center(doc, view, view.point(p["location"]), p)
        for cut in cuts:
            cut.parent = view
        sections = draw_sections(extra, cuts, remaining, faces, False, [], start)
        unseen = {row["id"] for row in holes} - {r["id"] for group in select.hole_groups for r, *_ in group}
        annotate_recesses(extra, sections, faces, holes, pockets, remaining, unseen, marked)
        items, _ = save_draft(extra, meta, sections, folder)
        if not items or {i["view"] for i in items} != {"section_" + s["id"][0] for s in sections}:
            return None
        for path in folder.iterdir():
            name = path.name.removeprefix("sheet") if path.name.startswith("sheet") else "_" + path.name
            path.rename(stage / ("supplement" + name))
    pending[:] = remaining
    select.gaps.extend(extra.gaps)
    select.matched.update(extra.matched)
    heading = next(e for e in select.doc.modelspace().query("TEXT") if e.dxf.text == "机械零件三视图")
    heading.dxf.text = "机械零件三视图    1 / 2    另见补充断面图"
    return {
        "print_scale": meta["scale"],
        "section_count": len(sections),
        "dimension_count": len(items),
        "sections": sections,
        "by_view": dict(Counter(i["view"] for i in items)),
        "verified_handles": [i["dimension_handle"] for i in items],
        "features": [i["feature"] for i in items],
    }


def annotate_sections(select, stage, shape, faces, axial, holes, pockets=()):
    pending = [r for r in select.items if bore_dimension(r)] + select.unseen_seats
    main, more = plan_sections(select, shape, faces, axial, pending)
    sections = draw_sections(select, main, pending, faces, axial, holes) if main else []
    if not sections:
        select.gaps.append("本次未取得可用的轴向断面，孔深和内部结构需补核")
        select.gaps.extend(row["feature"] + " 缺少可核实的断面" for row in select.unseen_seats)
        return [], None
    select.items[:] = [r for r in select.items if not bore_dimension(r)]
    marked = set()
    if not axial and pockets:
        more = add_pocket_cuts(select, shape, main, more, pockets)
        annotate_recesses(select, sections, faces, holes, pockets, pending, set(), marked)
    extra = (
        extra_sheet(select, stage, more, pending, faces, len(sections), holes, pockets, marked)
        if more
        else None
    )
    if not axial:
        for d in pending:
            if d.get("edge_a"):
                select.items.append({**d, "unsectioned": True})
            select.gaps.append(d["feature"] + " 未在可用断面中核实，需补充轴向视图")
    return sections, extra


def draft_state(items, gaps):
    if not items:
        return "projection_only", "仅有投影。先核实实体和视向，再补标尺寸。"
    if gaps:
        return "partial", "有待核项。按 review.json 的 coverage_gaps 逐项核对、补图。"
    return "ready_for_review", "已生成标注稿。核对图面、设计要求与尺寸关联后由工程师审图。"


def perpendicular_bores(axes):
    return any(abs(Vec3(a).dot(b)) < 1e-8 for a, b in combinations(axes, 2))


def auto_job(req, stage):
    source = Path(req["source"])
    sha = digest(source)
    loaded = read_step(source)
    shape, units, volumes = loaded
    volume_check(shape, volumes)
    faces = list(face_info(shape))
    single = len(volumes) == 1
    gear, gear_issue = None, None
    if single:
        try:
            gear = gear_geometry.detect(faces, volumes[0]["volume_mm3"], req.get("gear"), req.get("right"))
        except ValueError as exc:
            if req.get("gear") is not None:
                raise
            # A periodic spline or an interrupted rim must never break normal
            # STEP projection when the caller did not request a gear.
            gear_issue = f"疑似齿圈未通过验证，保留原轮廓。{exc}"
    if req.get("gear") is not None and gear is None:
        raise ValueError("未能从单实体核实完整直齿圆柱齿轮，请检查齿圈与端面。")
    path = round_path(faces, volumes[0]["volume_mm3"]) if single and not gear else None
    tools = advise(source, sha, stage) if single and not gear else {}
    for name, info in tools.items():
        write(stage / (name + ".json"), info)
    features = tools.get("quiddity", {}).get("data", {})
    proposal = tools.get("draftwright", {}).get("data", {})
    rows = features.get("records", [])
    records = [r for r in rows if r.get("evidence_status") == "verified"]
    if gear:
        dirs = gear.directions(req)
        choice = {"method": "spur gear", "right": list(gear.axis)}
        project(source, stage, dirs, loaded=loaded, probed=gear_drawing.projections(gear, dirs))
    else:
        dirs, choice = choose_views(faces, records, req, path, shape)
        project(source, stage, dirs, loaded=loaded)
    geo = read(stage / "geometry.json")
    geo.update(path=path, choice=choice)
    if gear:
        geo["gear"] = gear.data
    write(stage / "geometry.json", geo)
    holes = [r for r in records if r["family"] == "holes"]
    axial = choice["method"] == "coaxial"
    section_needed = any(p["bottom"] != "through" or p.get("cbore") for p in (r["parameters"] for r in holes))
    section_planned = not path and (section_needed or (req["mode"] == "professional" and bool(holes)))
    axes = [Vec3(h["parameters"]["axis"]) for h in holes] if section_planned else []
    perpendicular = perpendicular_bores(axes)
    meta = make_sheet(
        stage, geo, auto=True, section=section_planned or bool(gear), perpendicular_bores=perpendicular
    )
    (stage / "sheet.dxf").rename(stage / "base.dxf")
    doc = ezdxf.readfile(stage / "base.dxf")
    scale = meta["scale"]
    views = {k: View(doc, v, k, meta) for k, v in geo["views"].items()}
    select = Selection(doc, views, proposal, axial_planes(views["front"], faces) if axial else ())
    gaps = select.gaps
    notices = [info["warning"] for info in tools.values() if "warning" in info]
    gaps.extend(notices)
    if gear_issue:
        gaps.append(gear_issue)
    assembly = input_checks(features, volumes, shape, gaps)
    sections, extra = [], None
    if gear:
        meta["gear"] = gear.data
        sections = gear_drawing.annotate(select, shape, faces, gear)
    elif single:
        select.select(records, axial, path, section_planned, faces=faces)
        check_curve_spans(select, shape)
        if section_planned:
            sections, extra = annotate_sections(
                select, stage, shape, faces, axial, holes, list(rectangular_pockets(records))
            )
    items, derived_count = save_draft(select, meta, sections, stage, geo["net_volume_mm3"])
    if single and not path and not gear:
        all_items = items + (read(stage / "supplement_dimensions.json")["items"] if extra else [])
        gaps.extend(unresolved_levels(records, all_items, axial))
    if extra:
        drawn = {i["feature"] for i in items}.union(extra["features"])
        for row in records:
            name = row["id"]
            if row["family"] == "pockets" and all(name + " 腔" + label in drawn for label in "长宽深"):
                gaps[:] = [g for g in gaps if g != name + " 特征需单独复核"]
            if name + " 孔径" in drawn:
                gaps[:] = [g for g in gaps if g != name + " 未找到沿孔轴的等径可见整圆，需辅助视图"]
    if digest(source) != sha or geo["sha256"] != sha:
        raise ValueError("运行期间源文件发生变化，结果作废。")
    state, action = draft_state(items, gaps)
    summary = {
        "draft_state": state,
        "gap_count": len(gaps),
        "next_action": action + (" 请与 supplement.pdf 补充断面图一并查看。" if extra else ""),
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
        "by_view": dict(Counter(i["view"] for i in items)),
        "section_count": len(sections),
        "supplement_dimension_count": extra["dimension_count"] if extra else 0,
        "supplement_section_count": extra["section_count"] if extra else 0,
        "requested_dimensions": len(select.items),
        "derived_count": derived_count,
        "unplaced_count": len(select.items) - len(items) - derived_count,
        "coverage_gaps": gaps,
        "status": "review_required",
        "manual_review_required": True,
        "warnings": [NATIVE_REVIEW, *notices],
    }
    if not single:
        summary["warnings"].append(geo["warnings"][-1])
    report = {
        **summary,
        "assembly": assembly,
        "engines": {
            name: {"version": info["version"], "ok": "error" not in info} for name, info in tools.items()
        },
        "section": sections[0] if sections else None,
        "sections": sections,
        "supplement": extra,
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
    if gear:
        report["features"]["spur_gears"] = 1
        report["gear"] = gear.data
    write(stage / "review.json", report)
    return summary
