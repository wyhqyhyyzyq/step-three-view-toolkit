"""Supplement the same projection with verified bore cuts and previously unplaced dimensions."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import ezdxf
from automatic import (
    Supplement,
    attach_extra,
    clearance_report,
    extra_sheet,
    prepare_draft,
    refine_dimension,
    save_draft,
    save_extra,
)
from ezdxf.math import Vec2
from job import digest, make_sheet, read, write
from project_step import read_step
from recognition import face_info, resolve_bore_diameters
from section_choice import measured_counterbores
from sections import additional_cuts, named_walls
from selection import Selection, View, centers, hole_center


def pending_diameters(rows, items):
    """Never repeat a callout already attached to a group on either page."""
    shown = {
        (source, item["feature"].split()[-1])
        for item in items
        for source in item.get("sources", [])
    }
    for row in rows:
        key, p = row["id"], row["parameters"]
        if p["bottom"] not in ("through", "flat") or any(
            p.get(k) for k in ("csink", "spotface", "far_steps")
        ):
            continue
        for label, part in (("孔径", p), ("沉孔直径", p.get("cbore"))):
            if part and (key, label) not in shown:
                yield {
                    "feature": f"{key} {label}",
                    "expected_mm": part["diameter"],
                    "sources": [key],
                    "plan_hints": [],
                }


def prepare_detail(
    base,
    folder,
    select,
    shape,
    faces,
    holes,
    missing,
    items,
    start,
    recovered=None,
):
    rows = [r for r in holes if r["id"] in missing and "_bore_axis" in r]
    # Aligned openings on a split wall can refer to different machining operations.
    # Show their actual sections without guessing a quantity or repeating a diameter.
    pending = list(
        pending_diameters(
            [r for r in rows if r["id"] not in select.ambiguous_holes], items
        )
    )
    cuts = additional_cuts(select, shape, faces, rows, pending, named=True)
    if not cuts:
        return None
    chosen = {r["id"] for cut in cuts for r in cut.features}
    pending = [d for d in pending if d["sources"][0] in chosen]
    params = {r["id"]: r["parameters"] for r in rows}
    page = extra_sheet(
        select,
        base,
        folder,
        cuts,
        pending,
        faces,
        start,
        [],
        [],
        set(),
        detail=True,
    )
    if not page:
        return None
    proofs = [b for s in page.sections for b in s["bores"]]
    proved = {b["hole"] for b in proofs}
    if (
        not proved
        or any(not named_walls(b, params[b["hole"]]) for b in proofs)
        or any(not set(d["sources"]) <= proved for d in page.items)
    ):
        raise ValueError("附图尺寸与实际过轴孔壁不符。")
    unplaced = len(page.select.items) - len(page.items) + len(pending)
    if recovered is not None:
        page.recover(select, recovered)
    page.layout.separate_counterbores(page.select.doc, page.items)
    for spec in pending:
        select.gaps.append(spec["feature"] + " 附图未取得可标注的孔壁，需复核")
    return page, {"holes": sorted(proved), "unplaced_count": unplaced}


def save_detail(select, stage, folder, prepared, crossings):
    if not prepared:
        return None
    page, evidence = prepared
    return save_extra(select, stage, folder, page, stem="detail", crossings=crossings) | evidence


def section_job(req, stage):
    """One explicitly requested unresolved hole on an immutable v3 automatic draft."""
    base, source, key = Path(req["base"]), Path(req["source"]), req["hole"]
    report, geo = read(base / "review.json"), read(base / "geometry.json")
    sha = digest(source)
    if (
        sha != report["source_sha256"]
        or sha != geo["sha256"]
        or key not in report["unsectioned_holes"]
    ):
        raise ValueError("请选择同一 STEP 和本任务尚未过轴核实的孔号。")
    if (
        report["solid_count"] != 1
        or geo.get("path")
        or geo.get("gear")
        or geo.get("thread_conventions")
        or report["view_choice"]["method"] == "coaxial"
    ):
        raise ValueError("本附图仅适用于普通单件的正交孔。")
    shape, _, _ = read_step(source)
    faces = list(face_info(shape))
    data = read(base / "quiddity.json")["data"]
    if data["source_sha256"] != sha or data["coordinate_space"] != "file":
        raise ValueError("孔特征与源文件不符。")
    rows = [
        r
        for r in data["records"]
        if r["family"] == "holes" and r["evidence_status"] == "verified"
    ]
    holes = list(measured_counterbores(rows, faces))
    resolve_bore_diameters(holes, faces)
    meta = read(base / "sheet_data.json")
    doc = ezdxf.readfile(base / "base.dxf")
    views = {k: View(doc, v, k, meta) for k, v in geo["views"].items()}
    select = Selection(doc, views, {})
    select.holes(holes)
    select.gaps.clear()
    if key in select.ambiguous_holes:
        select.gaps.append(key + " 同轴重叠孔需确认数量和入口")
    items = read(base / "dimensions.json")["items"]
    for page in ("supplement", "detail", "focus"):
        if report.get(page):
            items.extend(read(base / f"{page}_dimensions.json")["items"])
    start = (
        report["section_count"]
        + report["supplement_section_count"]
        + report.get("detail_section_count", 0)
    )
    crossings = []
    with TemporaryDirectory(dir=stage) as tmp:
        pending = prepare_detail(base, Path(tmp), select, shape, faces, holes, [key], items, start)
        info = save_detail(select, stage, Path(tmp), pending, crossings)
    if not info or key not in info["holes"]:
        raise ValueError(f"{key} 未取得可验证的过轴剖视，保留原图待核项。")
    if sha != digest(source) or req["review_sha256"] != digest(base / "review.json"):
        raise ValueError("源文件或原审图报告已变更。")
    result = {
        k: report[k]
        for k in (
            "source",
            "source_sha256",
            "status",
            "manual_review_required",
            "warnings",
        )
    }
    clearance, findings = clearance_report(crossings, info["dimension_count"])
    result.update(
        parent_job=req["job"],
        parent_review_sha256=req["review_sha256"],
        parent_draft_state=report["draft_state"],
        parent_gap_count=report["gap_count"],
        hole=key,
        detail_section_count=info["section_count"],
        dimension_count=info["dimension_count"],
        coverage_gaps=select.gaps,
        gap_count=len(select.gaps),
        **clearance,
        **findings,
        unplaced_count=info["unplaced_count"],
        next_action="核对 detail.pdf 与原主图、补页及原待核项。附图不改变原任务的审图状态。",
    )
    write(
        stage / "review.json",
        {
            **result,
            "detail": info,
            "model_association_verified": False,
            "files_sha256": {p.name: digest(p) for p in stage.iterdir() if p.is_file()},
        },
    )
    return result


def focus_page(stage, folder, select, name):
    # A conflict spanning several views needs the original first-angle layout.
    names = [name] if name else VIEW_LABEL
    meta = make_sheet(
        folder,
        read(stage / "geometry.json"),
        auto=True,
        source_dir=stage,
        focus=name,
    )
    (folder / "sheet.dxf").rename(folder / "base.dxf")
    doc = ezdxf.readfile(folder / "base.dxf")
    views = {k: View(doc, select.views[k].geo, k, meta) for k in names}
    extra = Selection(doc, views, {})
    for group in select.hole_groups:
        for row, v, _, _ in group:
            if v.name in views:
                view = views[v.name]
                p = row["parameters"]
                hole_center(doc, view, view.point(p["location"]), p)
    # Reuse slots already verified in the parent. A focus page needs only
    # their centre marks, never a second recognition or new callouts.
    for row, v in select.slots:
        if v.name in views:
            view = views[v.name]
            p = row["parameters"]
            a, b = view.point(p["end_lo"]), view.point(p["end_hi"])
            rx, ry = p["length"] / 2, p["width"] / 2
            if abs((b - a).y) > abs((b - a).x):
                rx, ry = ry, rx
            centers(doc.modelspace(), view, a.lerp(b), rx, ry)
    layout, items, _ = prepare_draft(extra, meta, [])
    return Supplement(extra, meta, [], layout, items)


def ratio(scale):
    return f"{scale:g}:1" if scale >= 1 else f"1:{1 / scale:g}"


VIEW_LABEL = {"front": "主视图", "top": "俯视图", "left": "左视图"}


def caption(page, title, number, total, note):
    label = next(e for e in page.select.doc.modelspace().query("TEXT")
                 if "与主图合用" in e.dxf.text or e.dxf.text.startswith("机械零件三视图"))
    label.dxf.text = f"{title}    {number} / {total}    {note}"


def focus_caption(page, parent, number, title):
    label = VIEW_LABEL[next(iter(page.select.views))] if len(page.select.views) == 1 else "三视图"
    caption(page, title, number, number, f"见第 1 页{label} {ratio(parent.layout.scale)}")


def add_focus(stage, main, crossings, number):
    """Place the busiest single parent view on one new A3 page. Keep projection handles."""
    select = main.select
    specs = select.focus_targets
    if not specs:
        return None
    name = Counter(spec["view"] for spec in specs).most_common(1)[0][0]
    with TemporaryDirectory(dir=stage) as tmp:
        folder = Path(tmp)
        page = focus_page(stage, folder, select, name)
        for spec in specs:
            item = refine_dimension(page.select, page.layout, spec)
            if item:
                page.items.append(item)
        if not page.items:
            return None
        focus_caption(page, main, number, "定形尺寸核查附图")
        info = save_extra(select, stage, folder, page, stem="focus", crossings=crossings)
        info["parent"] = name
        return info


def move_ring_pair(stage, main, group, number):
    """Trial both callouts on a larger copy of the same view. Keep the originals until readback."""
    from circle_layout import minimum_gap, plan_group, print_separated
    from placement import remove_dimension

    name = group[0]["view"]
    with TemporaryDirectory(dir=stage) as tmp:
        folder = Path(tmp)
        try:
            page = focus_page(stage, folder, main.select, name)
            doc, scale = page.select.doc, page.layout.scale
            if scale <= main.layout.scale or minimum_gap(doc, scale, group) <= 0:
                return None
            # Retain every original member, including circles without a direct leader.
            parent = main.select.views[name]
            child = page.select.views[name]
            for spec in group:
                for h in spec["circle_handles"]:
                    a = main.select.doc.entitydb[h]
                    b = doc.entitydb[h]
                    if (b not in child.circles or abs(b.dxf.radius - a.dxf.radius) > 1e-8
                            or (Vec2(a.dxf.center) - parent.origin).distance(Vec2(b.dxf.center) - child.origin) > 1e-8):
                        return None
            trial = plan_group(doc, page.layout, [], group)
            if not trial:
                return None
            _, layout, added = trial
            if len(added) != len(group):
                return None
            layout.replace(doc, page.items, [], added)
            focus_caption(page, main, number, VIEW_LABEL[name] + "孔径放大")
            hits = []
            save_draft(page.select, page.meta, [], folder, layout, page.items, [], crossings=hits, sheet="focus")
            saved = ezdxf.readfile(folder / "sheet.dxf")
            if hits or not print_separated(folder / "sheet.pdf", saved, scale, group):
                return None
        except (ValueError, ezdxf.DXFError):
            return None
        info = attach_extra(main.select, stage, folder, page, "focus")
        info.update(parent=name, moved_from_sheet=info["features"], parent_scale=main.layout.scale,
                    net_ring_gap_mm=minimum_gap(saved, scale, group))
        for old in group:
            remove_dimension(main.select.doc, old)
            main.items.remove(old)
        return info


def separate_callouts(stage, main, derived, number):
    """Use the same projection on a clean sheet when local routing still leaves collisions."""
    from annotation import support, verify
    from placement import Layout, VisibleInk, remove_dimension

    doc, layout = main.select.doc, main.layout
    # Collision evidence needs the actual rendered text of every participant.
    for item in main.items:
        verify(doc, item)
    hits = Layout(doc, layout.scale, layout.limits).check_saved(doc, main.items)
    if not hits:
        return None
    required = {name for rule in derived for name in rule["depends"]}
    blocked = {handle for hit in hits for handle in hit["handles"]}
    targets = [d for d in main.items if d["dimension_handle"] in blocked
               and d["view"] in VIEW_LABEL and d["feature"] not in required and not d.get("axes")
               and (d["kind"] in ("diameter", "radius") or d.get("slot_ends"))]
    handles = {d["dimension_handle"] for d in targets}
    if any(handles.isdisjoint(h["handles"]) for h in hits):
        return None

    names = {d["view"] for d in targets}
    name = targets[0]["view"] if len(names) == 1 else None
    if not name and not read(stage / "geometry.json")["bodies"][0].get("supplementary_geometry", {}).get("solid_only"):
        return None
    with TemporaryDirectory(dir=stage) as tmp:
        folder = Path(tmp)
        page = focus_page(stage, folder, main.select, name)
        drawing = page.select.doc
        visible = VisibleInk(drawing, page.layout.scale)
        edges = {k: {edge.dxf.handle for edge in page.select.views[k].edges} for k in names}

        def clear(item, lines, tips):
            return not visible.hits(tips, item)

        for spec in targets:
            view = spec["view"]
            parent, child = main.select.views[view], page.select.views[view]
            if any(spec[k] not in edges[view] for k in ("edge_a", "edge_b") if k in spec):
                return None
            points, value = support(doc, spec)
            projected, child_value = support(drawing, spec)
            if abs(value - child_value) > 1e-8:
                return None
            if any((a - parent.origin).distance(b - child.origin) > 1e-8
                   for a, b in zip(points, projected, strict=True)):
                return None
            item = page.layout.place(drawing, spec, refine=True, accept=clear)
            if not item:
                return None
            verify(drawing, item)
            if item["displayed"] != spec["displayed"]:
                return None
            page.items.append(item)

        # Only transfer once the entire group survived DXF readback and rendering.
        focus_caption(page, main, number, "定形尺寸核查附图")
        conflicts = []
        save_draft(page.select, page.meta, [], folder, page.layout, page.items, [],
                   crossings=conflicts, sheet="focus")
        if conflicts:
            return None
        info = attach_extra(main.select, stage, folder, page, "focus")
        info.update(parent=name or "orthographic", moved_from_sheet=info["features"], parent_scale=layout.scale,
                    resolved_conflicts=hits)
        for old in targets:
            remove_dimension(doc, old)
            main.items.remove(old)
        return info


def number_sheets(main, supplement, detail, focus):
    if not (detail or focus):
        return
    total = 1 + sum(bool(page) for page in (supplement, detail, focus))
    links = []
    if supplement:
        title = "补充剖视图" if all(s["kind"] == "section_view" for s in supplement.sections) else "补充剖视与断面"
        caption(supplement, title, 2, total, "与主图合用")
        links.append(title)
    if detail:
        caption(detail, "过轴剖视核查附图", 2 + int(bool(supplement)), total, "与主图合用")
        links.append("过轴剖视")
    if focus:
        label = "孔径放大" if "net_ring_gap_mm" in focus else "定形附图"
        view = "三视图" if focus["parent"] == "orthographic" else VIEW_LABEL[focus["parent"]]
        links.append(f"第 {total} 页{view}{label} {ratio(focus['print_scale'])}")
    caption(main, "机械零件三视图", 1, total, "另见" + "、".join(links))


def finish_placements(stage, main, supplement, pending, missing, recovered, crossings, *, imported_derived=None):
    """Use measured sections first. Consider remaining unsectioned hole groups only."""
    from circle_layout import blocked_groups, minimum_gap, replace_group

    select, layout, items = main.select, main.layout, main.items
    detail = pending[0] if pending else None
    other = (supplement.items if supplement else []) + (detail.items if detail else [])
    unresolved = set(missing) - select.ambiguous_holes
    groups = blocked_groups(select.doc, layout.scale, items, unresolved, other)
    number = 2 + int(bool(supplement)) + int(bool(detail))
    focus = add_focus(stage, main, crossings, number) if recovered is not None else None
    if focus:
        for feature in focus["features"]:
            select.gaps.remove(feature + " 未能无冲突排布")
            recovered.append(feature)
    for group in groups:
        if len(group) == 2 and minimum_gap(select.doc, layout.scale, group) <= 0:
            if not focus:
                focus = move_ring_pair(stage, main, group, number)
                if focus:
                    continue
            select.gaps.append("、".join(d["feature"] for d in group)
                               + " 主图同心圈印线粘连，未取得成组可辨放大图，保留原标注待核")
        else:
            replace_group(select.doc, layout, items, group)
    if imported_derived is not None and not focus:
        focus = separate_callouts(stage, main, imported_derived, number)
    number_sheets(main, supplement, detail, focus)
    return focus
