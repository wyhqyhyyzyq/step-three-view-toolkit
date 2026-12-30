"""End-to-end automatic draft, kept separate from the existing manual jobs."""

from collections import Counter
from dataclasses import dataclass, replace
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import ezdxf
import gear_drawing
import gear_geometry
import project_step
from annotation import TOL, create, display_mm, verify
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
from local_sections import local_sections
from machining import unresolved_levels
from placement import (
    Layout,
    geometry,
    linear_pairs,
    remove_dimension,
    reroute_leaders,
)
from pocket_sections import add_pocket_cuts, annotate_recesses, covered_pockets, rectangular_pockets
from project_step import project, read_step
from recognition import (
    advise,
    choose_views,
    face_info,
    resolve_bore_diameters,
    round_path,
    uncovered_levels,
    volume_check,
)
from section_choice import measured_counterbores
from section_visibility import simplify, verify_visibility
from sections import additional_cuts, depth_label, draw_sections, mark_local_bores, plan_sections
from selection import Selection, View, alternatives, hole_center
from thread_views import drawing_shape, has_side_view, thread_marks, verify_threads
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


def refine_dimension(select, layout, spec):
    """Retry the same measurement on visible edges of its original projected view."""
    view = select.views.get(spec["view"])
    if view is None or "axes" in spec:
        return None
    visible = {curve["dxf_handle"] for curve in view.geo["visible"]}
    for choice in (spec, *alternatives(spec, select.views)):
        if choice["kind"] != spec["kind"] or not all(
            choice[k] in visible for k in ("edge_a", "edge_b") if k in choice
        ):
            continue
        item = layout.place(select.doc, choice, refine=True)
        if item:
            verify(select.doc, item)
            return item
    return None


@dataclass
class Supplement:
    select: Selection
    meta: dict
    sections: list
    layout: Layout
    items: list

    def accepts(self, spec):
        # Created axes and dimensions in the primary DXF have different handles.
        return (
            "axes" not in spec and spec["view"] == self.sections[0]["parent"]
            and spec["feature"].startswith(("holes/", "slots/", "fillets/"))
        )

    def place_seat(self, spec):
        """Retry a blocked counterbore on another through-axis member of the same group."""
        doc = self.select.doc
        j = int(spec["kind"] == "vertical")
        for section in self.sections:
            axis = Vec3(section["screen_right" if j else "screen_up"])
            for proof in section["bores"]:
                if proof["hole"] not in spec["sources"] or len(proof["parts"]) != 2:
                    continue
                seat, bore = proof["parts"]
                a, b = map(Vec3, seat["ends_3d"])
                depth = a.distance(b)
                diameter = seat["diameter_mm"]
                if (diameter <= bore["diameter_mm"] or abs(abs((b - a).dot(axis)) - depth) > TOL
                        or abs(diameter - spec["expected_mm"]) > TOL or abs(depth - spec["depth_mm"]) > TOL
                        or display_mm(diameter) != display_mm(spec["expected_mm"])
                        or display_mm(depth) != display_mm(spec["depth_mm"])):
                    continue
                # Use the opening end, away from the narrower bore, on both walls.
                c, d = map(Vec3, bore["ends_3d"])
                side = 1 if (a.lerp(b) - c.lerp(d)).dot(axis) > 0 else -1
                target = dict(spec, view="section_" + section["id"][0], sides=[side, -side],
                              cylinder_face=seat["cylinder_face"], witness_id=proof["hole"])
                for key, handle in zip("ab", seat["walls"], strict=True):
                    wall = doc.entitydb[handle].dxf
                    target["edge_" + key] = handle
                    target["point_" + key] = "start" if side * (wall.start[1 - j] - wall.end[1 - j]) > 0 else "end"
                if not depth_label(doc, target, depth, True):
                    return False
                item = self.layout.place(doc, target, refine=True)
                if item:
                    verify(doc, item)
                    self.items.append(item)
                    return True
        return False

    def place(self, spec):
        if spec.get("true_diameter") and spec.get("counterbore") and spec.get("count", 1) > 1:
            return self.place_seat(spec)
        if not self.accepts(spec):
            return False
        choices = (spec, *alternatives(spec, self.select.views))
        for choice in choices:
            item = self.layout.place(self.select.doc, choice)
            if item is not None:
                verify(self.select.doc, item)
                self.items.append(item)
                return True
        if spec.get("slot_ends") and spec["feature"].endswith(" 槽宽"):
            for choice in choices:
                if choice["kind"] == spec["kind"]:
                    trial = self.layout.insert_width(self.select.doc, self.items, choice)
                    if trial:
                        self.layout = trial
                        return True
        return False

    def transfer_location(self, select, item, required):
        """A projected location may change sheets, never witnesses, source group or value."""
        if (not self.accepts(item) or not item["feature"].endswith((" 定位X", " 定位Y"))
                or item["feature"] in required):
            return False
        matches = [s for s in select.items if s["feature"] == item["feature"]]
        if len(matches) != 1:
            return False
        doc = self.select.doc
        trial = self.layout.fork()
        shapes = [geometry(doc.entitydb[s["dimension_handle"]], trial.scale) for s in self.items]
        leaders = [g[1] for s, g in zip(self.items, shapes, strict=True) if s["kind"] in ("radius", "diameter")]
        moved = trial.plan(doc, item, leaders=leaders)
        if not moved:
            return False
        lines = [s[1] for s in shapes] + [trial.ink[-2]]
        if any(len(self.items) in pair for pair in linear_pairs([*self.items, moved], lines)):
            return False
        moved["dimension_handle"] = create(doc, moved, trial.scale).dxf.handle
        verify(doc, moved)
        self.layout = trial
        self.items.append(moved)
        select.items.remove(matches[0])
        return True

    def separate_arrows(self, select, layout, items, originals, required):
        """Only repair actual arrow penetrations. Keep unsuccessful trials off both sheets."""
        doc = select.doc
        for d in items.copy():
            if (d.get("slot_ends") and d in items and d["kind"] in ("horizontal", "vertical")
                    and layout.arrow_clash(doc, [d], items)):
                layout.separate_width(doc, items, d)
        # The width repair may have rebuilt location objects. Group only live handles.
        groups = {}
        for d in items:
            if d.get("axes") and d["feature"] in originals:
                key = (d["view"], d["kind"], d["edge_a"], d["point_a"])
                groups.setdefault(key, []).append(d)
        for group in groups.values():
            if len(group) < 2 or not layout.arrow_clash(doc, group, group):
                continue
            added, blocked = layout.distribute(doc, items, group)
            if blocked:
                targets = [originals[d["feature"]] for d in blocked]
                chain = [direct for _, direct in targets]
                if (any(not self.accepts(d) or d["feature"] in required for d in chain)
                        or len({(d["kind"], d["edge_a"], d["point_a"]) for d in chain}) != 1):
                    continue
                trial = self.layout.fit_chain(self.select.doc, self.items, chain)
                if not trial:
                    continue
                self.layout = trial
                for spec, _ in targets:
                    select.items.remove(spec)
            layout.replace(doc, items, group, added)

    def restore_centres(self, select, items, originals, required, blocked):
        """Only after local reflow fails, use the verified parent circle instead of a projected axis."""
        for i, d in enumerate(items.copy()):
            if not any(i in pair for pair in blocked) or d["feature"] not in originals:
                continue
            _, direct = originals[d["feature"]]
            if (d["kind"] == direct["kind"] and direct["point_b"] == "center"
                    and any(axis["circle"] == direct["edge_b"] for axis in d["axes"])
                    and self.transfer_location(select, direct, required)):
                remove_dimension(select.doc, d)
                items.remove(d)
                blocked = {pair for pair in blocked if i not in pair}

    def recover(self, select, recovered):
        # Reuse a matching parent before making an extra page for one callout.
        for spec in select.focus_targets.copy():
            item = refine_dimension(self.select, self.layout, spec)
            if item:
                self.items.append(item)
                select.items.remove(spec)
                select.focus_targets.remove(spec)
                select.gaps.remove(spec["feature"] + " 未能无冲突排布")
                recovered.append(spec["feature"])


def place_dimensions(select, layout, plan, supplement=None, recovered=None):
    derived = []
    doc, views = select.doc, select.views
    items = []

    demand = Counter(
        (s["view"], s["kind"]) for s in select.items
        if s["feature"] not in plan and not s["feature"].startswith("外形 ")
    )

    layout.demand = demand

    def place(spec):
        if spec["feature"].startswith("外形 ") or spec["feature"] == "端面总长":
            # A fallback can change both the view and the dimension direction.
            count = demand[spec["view"], spec["kind"]]
            spec = {**spec, "outer_lane": (count + 1) // 2 + (count >= 5)}
        return layout.place(doc, spec)

    def order(spec):
        if spec["feature"] in plan:
            return 4, 0
        kind = spec["kind"]
        if spec.get("outer_lane") and spec["view"].startswith("section_"):
            return -3, -spec["expected_mm"]
        if spec["feature"].startswith("外形 ") or spec["feature"] == "端面总长":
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

    failed, chains, originals = [], {}, {}
    for spec in sorted(select.items, key=order):
        original = spec.pop("_original", None)
        rule = plan.get(spec["feature"])
        if rule and set(rule["depends"]) <= {placed["feature"] for placed in items}:
            reference = {**spec, **(original or {})}
            reference.pop("axes", None)
            derived.append({**rule, "reference": reference})
            continue
        item = place(spec)
        if item is None and original:
            direct = {**spec, **original}
            direct.pop("axes")
            item = place(direct)
        if item is None:
            for choice_spec in alternatives(spec, views):
                item = place(choice_spec)
                if item is not None:
                    break
        if item is None and supplement:
            target = direct if original else spec
            if supplement.place(target):
                select.items.remove(spec)
                continue
            if supplement.accepts(target) and target["feature"].endswith((" 定位X", " 定位Y")):
                key = target["kind"], target["edge_a"], target["point_a"], target.get("pair_a")
                chains.setdefault(key, []).append((spec, target))
        if item is not None:
            items.append(item)
            if (original and item.get("axes") and spec["feature"].endswith((" 定位X", " 定位Y"))):
                direct = {**spec, **original}
                direct.pop("axes")
                originals[item["feature"]] = (spec, direct)
        elif (recovered is not None and spec["view"] in ("front", "top", "left")
              and spec["feature"].startswith(("fillets/", "chamfers/", "slots/"))
              and spec["feature"].endswith((" 圆角", " 倒角边长", " 槽宽", " 槽长"))):
            failed.append(spec)
        else:
            select.gaps.append(spec["feature"] + " 未能无冲突排布")
    # Only a complete chain on the same parent and datum can clear the original gaps.
    for group in chains.values():
        if len(group) < 2:
            continue
        trial = supplement.layout.fit_chain(supplement.select.doc, supplement.items, [s for _, s in group])
        if trial:
            supplement.layout = trial
            for spec, _ in group:
                select.items.remove(spec)
                select.gaps.remove(spec["feature"] + " 未能无冲突排布")
    # Retry only after ordinary placement, without displacing any successful dimensions.
    for spec in failed:
        item = refine_dimension(select, layout, spec)
        if item:
            items.append(item)
            recovered.append(item["feature"])
        else:
            select.focus_targets.append(spec)
            select.gaps.append(spec["feature"] + " 未能无冲突排布")
    if supplement:
        required = {name for rule in derived for name in rule["depends"]}
        reroute_leaders(
            doc, layout, items, transfer=lambda item: supplement.transfer_location(select, item, required)
        )
        supplement.separate_arrows(select, layout, items, originals, required)
    blocked = layout.separate_rulers(doc, items)
    if supplement:
        if blocked:
            supplement.restore_centres(select, items, originals, required, blocked)
        supplement.layout.separate_rulers(supplement.select.doc, supplement.items)
    layout.clear_radial_tips(doc, items)
    return items, derived


def bore_dimension(item):
    return item["kind"] == "diameter" and not item.get("bolt_circle")


def prepare_draft(select, meta, sections, volume=None, *, supplement=None, local=(), recovered=None):
    doc, scale = select.doc, meta["scale"]
    if sections and any(bore_dimension(i) and not i.get("unsectioned") for i in select.items):
        raise ValueError("有断面时禁止在圆视图重复标直径。")
    limits = {k: v.bounds for k, v in select.views.items()}
    evidence = [*sections, *local]
    other = supplement.sections if supplement else []
    visibility = simplify(select, [*evidence, *other], single=volume is not None or bool(evidence))
    meta["hidden_lines"] = visibility
    meta["thread_marks"] = thread_marks(select, select.threads)
    connect_centers(select)
    plan = symmetry_plan(select, volume) if volume else {}
    if volume:
        plan.update(aligned_plan(select, plan))
    layout = Layout(doc, scale, limits)
    items, derived = place_dimensions(select, layout, plan, supplement, recovered)
    return layout, items, derived


def save_draft(select, meta, evidence, stage, layout, items, derived, *, crossings, sheet="sheet"):
    doc, scale = select.doc, meta["scale"]
    doc.saveas(stage / "sheet.dxf")
    reopened = ezdxf.readfile(stage / "sheet.dxf")
    if reopened.units != 4 or reopened.audit().has_errors:
        raise ValueError("DXF 回读单位或图元异常。")
    verify_hatches(reopened, evidence, doc)
    if meta.get("gear"):
        gear_drawing.verify_gear(reopened, meta["gear"])
    verify_visibility(reopened, select.views, meta["hidden_lines"], evidence)
    verify_threads(reopened, meta["thread_marks"])
    for item in items:
        verify(reopened, item)
        if item.get("rounding_tie"):
            select.gaps.append(f"{item['feature']} 原值处于两位小数舍入边界，复核显示值")
    verify_derived(reopened, items, derived)
    hits = Layout(reopened, scale, layout.limits).check_saved(reopened, items)
    for hit in hits:
        crossings.append({"sheet": sheet, **hit})
        label = {
            "linear": "线性尺寸线交叉", "leader": "引线交叉", "arrow": "箭头遮挡", "outline": "轮廓穿入箭头"
        }[hit["kind"]]
        if hit["kind"] == "outline":
            label += " [" + ",".join(hit["outlines"]) + "]"
        select.gaps.append(f"{sheet}.dxf {label}待核 " + " / ".join(
            f"{name} {' '.join(text)} [{handle}]"
            for name, text, handle in zip(hit["features"], hit["displayed"], hit["handles"], strict=True)
        ))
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


def extra_sheet(select, stage, folder, cuts, pending, faces, start, holes, pockets, marked, *, detail=False):
    """One extra sheet for the remaining bores, independently scaled from the same projection."""
    parent = cuts[0].parent
    remaining = pending.copy()
    meta = make_sheet(folder, read(stage / "geometry.json"), auto=True, cuts=cuts, source_dir=stage)
    (folder / "sheet.dxf").replace(folder / "base.dxf")
    doc = ezdxf.readfile(folder / "base.dxf")
    view = View(doc, parent.geo, parent.name, meta)
    # More than two ordinates within one 4 mm arrow length cannot simply
    # alternate sides. Keep a parent lane clear of the cutting symbols.
    ordinates = sorted({
        d["expected_mm"] * parent.scale for d in select.items
        if d.get("_original", {}).get("view") == parent.name and d["feature"].endswith(" 定位Y")
    })
    crowded = any(b - a < 4 for a, b in zip(ordinates, ordinates[2:], strict=False))
    setbacks = [min(24, view.bounds[0] - 35), min(42, 235 - view.bounds[2])]
    if not detail and (len(select.items) > 24 or crowded and min(setbacks) >= 6):
        view.mark_setback = setbacks
    extra = Selection(doc, {view.name: view}, {"dimensions": select.proposals})
    extra.threads = select.threads
    for group in select.hole_groups:
        for row, v, _, _ in group:
            if v is parent:
                p = row["parameters"]
                hole_center(doc, view, view.point(p["location"]), p)
    prepared = [replace(cut, parent=view) for cut in cuts]
    sections = draw_sections(extra, prepared, remaining, faces, False, [], start, supplement=True)
    unseen = {row["id"] for row in holes} - {r["id"] for group in select.hole_groups for r, *_ in group}
    annotate_recesses(extra, sections, faces, holes, pockets, remaining, unseen, marked)
    if detail:
        label = next(e for e in doc.modelspace().query("TEXT") if "与主图合用" in e.dxf.text)
        label.dxf.text = "过轴剖视核查附图    与主图合用"
    layout, items, _ = prepare_draft(extra, meta, sections)
    if len(sections) != len(cuts) or (not detail and len(items) != len(extra.items)):
        return None
    if not items and not any(s["bores"] for s in sections):
        return None
    pending[:] = remaining
    select.matched.update(extra.matched)
    if detail:
        return Supplement(extra, meta, sections, layout, items)
    heading = next(e for e in select.doc.modelspace().query("TEXT") if e.dxf.text == "机械零件三视图")
    title = "补充剖视图" if all(s["kind"] == "section_view" for s in sections) else "补充剖视与断面"
    heading.dxf.text = "机械零件三视图    1 / 2    另见" + title
    label = next(e for e in doc.modelspace().query("TEXT") if "与主图合用" in e.dxf.text)
    label.dxf.text = label.dxf.text.replace("补充剖视图", title)
    return Supplement(extra, meta, sections, layout, items)


def save_extra(select, stage, folder, page, *, crossings, stem="supplement"):
    meta, sections, items = page.meta, page.sections, page.items
    save_draft(page.select, meta, sections, folder, page.layout, items, [], crossings=crossings, sheet=stem)
    return attach_extra(select, stage, folder, page, stem)


def attach_extra(select, stage, folder, page, stem):
    meta, sections, items = page.meta, page.sections, page.items
    for path in folder.iterdir():
        name = path.name.removeprefix("sheet") if path.name.startswith("sheet") else "_" + path.name
        path.rename(stage / (stem + name))
    select.gaps.extend(page.select.gaps)
    return {
        "print_scale": meta["scale"],
        "section_count": len(sections),
        "dimension_count": len(items),
        "features": [i["feature"] for i in items],
        "sections": sections,
        "hidden_lines": meta["hidden_lines"],
        "thread_marks": meta["thread_marks"],
        "by_view": dict(Counter(i["view"] for i in items)),
        "verified_handles": [i["dimension_handle"] for i in items],
    }


def annotate_sections(select, stage, folder, shape, faces, axial, holes, path, pockets):
    pending = [r for r in select.items if bore_dimension(r)] + select.section_targets
    main, more = plan_sections(select, shape, faces, axial, pending, holes, path)
    # Leave both sides of a stepped central bore clear. The repeated bolt
    # diameter can use a different verified pair of walls on the second sheet.
    deferred = []
    if len(main) == 1 and len(main[0].proven) > 2 and more:
        shared = main[0].proven.intersection(*(c.proven for c in more))
        deferred = [d for i, d in enumerate(pending) if i in shared and d.get("count", 1) > 1]
        pending = [d for d in pending if d not in deferred]
    sections = draw_sections(select, main, pending, faces, axial, holes, path=path) if main else []
    pending.extend(deferred)
    if sections:
        select.items[:] = [r for r in select.items if not bore_dimension(r)]
    marked = set()
    if pockets:
        annotate_recesses(select, sections, faces, holes, pockets, pending, set(), marked)

    # A proven local cut can free a position for the second pocket direction.
    local = None
    if more and (not pending or pockets) and all(len(c.features) == 1 for c in more):
        local = local_sections(select, shape, faces, sections)
        shown = {b["hole"] for s in local for b in s["bores"]}
        more = [c for c in more if c.features[0]["id"] not in shown]
    if pockets:
        more = add_pocket_cuts(select, shape, main, more, pockets)

    def make_extra(cuts):
        return extra_sheet(select, stage, folder, cuts, pending, faces, len(sections), holes, pockets, marked.copy())

    extra = make_extra(more) if more else None
    if local is None and not axial:
        local = local_sections(select, shape, faces, sections + (extra.sections if extra else []))
    # A rejected pocket page has no usable witnesses. Still try a clean
    # through-axis page for the uncovered holes, as for an empty plan.
    if extra is None and not axial and not path:
        shown = {b["hole"] for s in sections + local for b in s["bores"]}
        missing = [h for h in holes if h["id"] not in shown]
        cuts = additional_cuts(select, shape, faces, missing, pending)
        if cuts:
            extra = make_extra(cuts)
    if local and pending:
        mark_local_bores(select, local, pending, holes)
    if not sections:
        select.items[:] = [r for r in select.items if not bore_dimension(r) or r in pending]
        for spec in select.section_targets:
            if spec in pending:
                select.gaps.append(spec["feature"] + " 孔口被遮挡或投影重合，需补充过轴断面")
        if not extra and not local and (holes or not pockets):
            select.gaps.append("本次未取得可用的轴向断面，孔深和内部结构需补核")
        return [], extra, local or []
    if not axial and not path:
        for d in pending:
            if d.get("kind") == "diameter":
                select.items.append({**d, "unsectioned": True})
            select.gaps.append(d["feature"] + " 未在可用断面中核实，需补充轴向视图")
    return sections, extra, local or []


def clearance_report(crossings, has_dimensions):
    """Keep ruler/ruler pairs separate from leaders on every saved sheet."""
    details = {"leader_crossings": [], "linear_crossings": [], "arrow_obstructions": [], "outline_obstructions": []}
    for hit in crossings:
        name = hit["kind"]
        details[name + ("_obstructions" if name in ("arrow", "outline") else "_crossings")].append(hit)
    return {
        "leader_crossing_count": len(details["leader_crossings"]),
        "linear_crossing_count": len(details["linear_crossings"]),
        "arrow_obstruction_count": len(details["arrow_obstructions"]),
        "outline_obstruction_count": len(details["outline_obstructions"]),
        "dxf_dimension_clearance_check": (
            "review_required" if crossings else "passed" if has_dimensions else "not_applicable"
        ),
    }, details


def reconcile_features(records, items, extra, focus, gaps):
    """Only dismiss warnings supported by dimensions actually drawn on these pages."""
    drawn = {i["feature"] for i in items}
    for attachment in (extra, focus):
        if attachment:
            drawn.update(attachment["features"])
    resolved = {name + " 特征需单独复核" for name in covered_pockets(records, drawn)}
    gaps[:] = [g for g in gaps if g not in resolved]
    if extra or focus:
        for row in records:
            name = row["id"]
            if name + " 孔径" in drawn:
                gaps[:] = [g for g in gaps if g != name + " 未找到沿孔轴的等径可见整圆，需辅助视图"]


def draft_state(items, gaps):
    if not items:
        return "projection_only", "仅有投影。先核实实体和视向，再补标尺寸。"
    if gaps:
        return "partial", "有待核项。按 review.json 的 coverage_gaps 逐项核对、补图。"
    return "ready_for_review", "已生成标注稿。核对图面、设计要求与尺寸关联后由工程师审图。"


def perpendicular_bores(axes):
    return any(abs(a.dot(b)) < 1e-8 for a, b in combinations(map(Vec3, axes), 2))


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
    if gear and req.get("gear") is None:
        # Keep provisional DXF layers, projection geometry and evidence together.
        # Only promote a fully verified gear job; retry on the original solid.
        with TemporaryDirectory(dir=stage) as tmp:
            trial = Path(tmp)
            try:
                summary = build_draft(req, trial, sha, loaded, faces, gear, None)
            except ValueError as exc:
                if digest(source) != sha:
                    raise
                gear = None
                gear_issue = f"疑似齿圈未通过专项标注验证，已回退普通三视图投影。{exc}"
            else:
                for file in list(trial.iterdir()):
                    file.rename(stage / file.name)
                return summary
    return build_draft(req, stage, sha, loaded, faces, gear, gear_issue)


def build_draft(req, stage, sha, loaded, faces, gear, gear_issue):
    source = Path(req["source"])
    shape, units, volumes = loaded
    single = len(volumes) == 1
    path = round_path(faces, volumes[0]["volume_mm3"]) if single and not gear else None
    tools = advise(source, sha, stage) if single and not gear else {}
    for name, info in tools.items():
        write(stage / (name + ".json"), info)
    features = tools.get("quiddity", {}).get("data", {})
    proposal = tools.get("draftwright", {}).get("data", {})
    rows = features.get("records", [])
    records = list(measured_counterbores((r for r in rows if r.get("evidence_status") == "verified"), faces))
    resolve_bore_diameters(records, faces)
    if gear:
        display, threads = shape, []
        dirs = gear.directions(req)
        choice = {"method": "spur gear", "right": list(gear.axis)}
        project(source, stage, dirs, loaded=loaded, probed=gear_drawing.projections(gear, dirs))
    else:
        display, threads = drawing_shape(shape, faces, records, volumes[0]["volume_mm3"]) if single else (shape, [])
        # HLR probes belong only to this job and its presentation shape.
        probed = {}

        def curves_for(*direction):
            if direction not in probed:
                probed[direction] = project_step.projected_curves(display, *direction)
            return probed[direction]

        dirs, choice = choose_views(faces, records, req, path, curves_for)
        if display is not shape:
            # Workers reopen the raw STEP. Keep all simplified thread views on the same solid.
            for direction in dirs.values():
                curves_for(*direction)
        raw_threads = display is shape and any(r["family"] == "modelled_threads" for r in records)
        project(source, stage, dirs, loaded=(display, units, volumes), probed=probed, raw_threads=raw_threads)
        probed.clear()
    geo = read(stage / "geometry.json")
    if any(not has_side_view(geo["views"], thread) for thread in threads):
        display, threads = shape, []
        project(source, stage, dirs, loaded=loaded, raw_threads=True)
        geo = read(stage / "geometry.json")
    geo.update(path=path, choice=choice, thread_conventions=threads)
    if req.get("sldprt"):
        geo["source_format"] = "SLDPRT"
    if gear:
        geo["gear"] = gear.data
    write(stage / "geometry.json", geo)
    holes = [r for r in records if r["family"] == "holes"]
    axial = choice["method"] == "coaxial"
    pockets = [] if axial or path else list(rectangular_pockets(records, faces))
    section_planned = bool(holes or pockets) or sum(r["family"] == "slots" for r in records) > 1
    perpendicular = section_planned and perpendicular_bores(h["parameters"]["axis"] for h in holes)
    meta = make_sheet(
        stage, geo, auto=True, section=section_planned or bool(gear), perpendicular_bores=perpendicular
    )
    (stage / "sheet.dxf").rename(stage / "base.dxf")
    doc = ezdxf.readfile(stage / "base.dxf")
    scale = meta["scale"]
    views = {k: View(doc, v, k, meta) for k, v in geo["views"].items()}
    select = Selection(doc, views, proposal, axial_planes(views["front"], faces) if axial else ())
    select.threads = threads
    gaps = select.gaps
    notices = [info["warning"] for info in tools.values() if "warning" in info]
    supplementary = volumes[0].get("supplementary_geometry")
    if supplementary:
        notices.append(project_step.supplementary_warning(supplementary))
    gaps.extend(notices)
    if gear_issue:
        gaps.append(gear_issue)
    assembly = input_checks(features, volumes, shape, gaps)
    datum_checks = select.check_datums(shape) if single and not (axial or path or gear) else []
    sections, page, local = [], None, []
    if gear:
        meta["gear"] = gear.data
        sections = gear_drawing.annotate(select, shape, faces, gear)
    elif single:
        select.select([r for r in records if r["family"] != "modelled_threads"], axial, path, section_planned, faces=faces)
        check_curve_spans(select, shape)
        for row in records:
            if row["family"] == "modelled_threads":
                if any(t["id"] == row["id"] for t in threads):
                    gaps.append(row["id"] + " 已按外螺纹简画，螺纹代号、有效长度及公差需按设计依据复核")
                else:
                    gaps.append(row["id"] + " 螺纹边界未核实，保留原始投影，需专项复核")
    with TemporaryDirectory(dir=stage) as tmp:
        folder = Path(tmp)
        if single and section_planned:
            sections, page, local = annotate_sections(
                select, stage, folder, display, faces, axial, holes, path, pockets
            )
            if not holes:
                shown = {p["slot"] for s in sections for p in s["slots"]}
                if any(r["id"] not in shown for r, v in select.slots):
                    gaps.append("部分槽未取得通过中心的剖视，保留相应虚线，需补核")
        elif select.section_targets:
            for spec in select.section_targets:
                gaps.append(spec["feature"] + " 孔口被遮挡或投影重合，需补充过轴断面")
        recovered = [] if req.get("assist") else None
        prepared = prepare_draft(
            select, meta, sections, geo["net_volume_mm3"], supplement=page, local=local, recovered=recovered
        )
        crossings = []
        if page:
            if recovered is not None:
                page.recover(select, recovered)
            reroute_leaders(page.select.doc, page.layout, page.items)
        elif recovered is not None:
            reroute_leaders(doc, prepared[0], prepared[1])
        supplement = page.sections if page else []
        covered = {b["hole"] for s in sections + supplement + local for b in s["bores"]}
        missing = [h["id"] for h in holes if h["id"] not in covered]
        ordinary = single and not (gear or axial or path or threads)
        pending_detail = detail = focus = None
        with TemporaryDirectory(dir=stage) as tmp_detail:
            if recovered is not None and ordinary and missing:
                from assist import prepare_detail

                pending_detail = prepare_detail(
                    stage, Path(tmp_detail), select, shape, faces, holes, missing,
                    prepared[1] + (page.items if page else []), len(sections + supplement), recovered,
                )
                if pending_detail:
                    covered.update(pending_detail[1]["holes"])
                    missing = [key for key in missing if key not in covered]
            if ordinary:
                from assist import finish_placements

                main = Supplement(select, meta, sections + local, prepared[0], prepared[1])
                # Removing free STEP geometry can shift the dimension lanes.
                # Reuse the same-view trial with its witness and collision checks.
                separate = req.get("sldprt") or (supplementary and supplementary["solid_only"])
                focus = finish_placements(stage, main, page, pending_detail, missing, recovered, crossings,
                                          imported_derived=prepared[2] if separate else None)
            items, derived_count = save_draft(select, meta, sections + local, stage, *prepared, crossings=crossings)
            extra = save_extra(select, stage, folder, page, crossings=crossings) if page else None
            if pending_detail:
                from assist import save_detail

                detail = save_detail(select, stage, Path(tmp_detail), pending_detail, crossings)
    if req.get("sldprt") and crossings:
        write(stage / "layout_conflicts.json", {
            "status": "rejected", "source_sha256": sha, "conflicts": crossings, "coverage_gaps": gaps,
            "manual_review_required": True, "review_required": True, "warnings": [NATIVE_REVIEW, *notices],
        })
        raise ValueError("SLDPRT 标注冲突未消除，本次图纸未发布。")
    if single and not path and not gear:
        all_items = items.copy()
        for label, info in (("supplement", extra), ("focus", focus), ("detail", detail)):
            if info:
                all_items.extend(read(stage / f"{label}_dimensions.json")["items"])
        # Keep a gap unless the supporting wall or the placed feature accounts for this level.
        open_levels = {g.split()[0] for g in uncovered_levels(records, faces, axial)}
        gaps.extend(g for g in unresolved_levels(records, all_items, axial) if g.split()[0] in open_levels)
    if pockets or extra or focus:
        reconcile_features(records, items, extra, focus, gaps)
    if detail:
        diameter_ids = {f.split()[0] for f in detail["features"] if f.endswith(" 孔径")}
        for i, gap in enumerate(gaps):
            key = gap.split()[0]
            if key in diameter_ids and gap == key + " 未找到沿孔轴的等径可见整圆，需辅助视图":
                gaps[i] = key + " 附图已核实孔径，主图孔口被遮挡，仍需复核入口和定位"
    if missing:
        gaps.append("未通过过轴剖切与孔壁复核，需补剖视：" + "、".join(missing))
    if digest(source) != sha or geo["sha256"] != sha:
        raise ValueError("运行期间源文件发生变化，结果作废。")
    state, action = draft_state(items, gaps)
    attached = [p for p in (extra, detail, focus) if p]
    total = len(items) + sum(p["dimension_count"] for p in attached)
    has_dimensions = total > 0
    clearance, findings = clearance_report(crossings, has_dimensions)
    summary = {
        "draft_state": state,
        "gap_count": len(gaps),
        **clearance,
        "next_action": action + (" 请与补页 supplement.pdf 一并查看。" if extra else ""),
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
        "sheet_count": 1 + len(attached),
        "total_dimension_count": total,
        "by_view": dict(Counter(i["view"] for i in items)),
        "section_count": len(sections),
        "local_section_count": len(local),
        "thread_count": len(threads),
        "hidden_line_count": meta["hidden_lines"]["kept"],
        "omitted_hidden_line_count": len(meta["hidden_lines"]["omitted"]),
        "sectioned_hole_count": len(covered),
        "unsectioned_holes": missing,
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
    if supplementary:
        summary["supplementary_geometry"] = supplementary
    if focus or recovered is not None:
        summary["focus_dimension_count"] = focus["dimension_count"] if focus else 0
    if focus:
        # Transferred and recovered callouts belong to the focus sheet alone.
        summary["requested_dimensions"] -= focus["dimension_count"]
        summary["unplaced_count"] -= focus["dimension_count"]
        if focus.get("moved_from_sheet"):
            summary["moved_to_focus"] = focus["moved_from_sheet"]
        summary["next_action"] += " 请一并核对定形尺寸附图 focus.pdf。"
    if recovered is not None:
        summary["recovered_dimensions"] = recovered
        summary["detail_section_count"] = detail["section_count"] if detail else 0
        summary["detail_dimension_count"] = detail["dimension_count"] if detail else 0
        if detail:
            summary["detail_unplaced_count"] = detail["unplaced_count"]
            summary["next_action"] += " 请一并核对过轴附图 detail.pdf。"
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
        "local_sections": local,
        "hidden_lines": meta["hidden_lines"],
        "thread_conventions": threads,
        "thread_marks": meta["thread_marks"],
        "supplement": extra,
        "view_choice": choice,
        "datum_checks": datum_checks,
        "features": dict(Counter(r["family"] for r in records)),
        "planning_problems": [x["code"] for x in proposal.get("problems", [])],
        "unmatched_plan": [d["id"] for d in proposal.get("dimensions", []) if d["id"] not in select.matched],
        "verified_handles": [d["dimension_handle"] for d in items],
        "manual_approval": False,
        **findings,
        "model_association_verified": False,
        "files_sha256": {p.name: digest(p) for p in stage.iterdir() if p.is_file()},
    }
    if focus:
        report["focus"] = focus
    if detail:
        report["detail"] = detail
    if gear:
        report["features"]["spur_gears"] = 1
        report["gear"] = gear.data
    write(stage / "review.json", report)
    return summary
