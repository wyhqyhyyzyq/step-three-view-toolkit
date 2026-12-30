"""Sections through measured axes. Only exact material edges can witness dimensions."""

from __future__ import annotations

from itertools import combinations, pairwise
from types import SimpleNamespace

from annotation import TOL, support
from compact import group_stations
from cut_regions import material, plane_regions
from ezdxf.enums import TextEntityAlignment
from ezdxf.fonts import fonts
from ezdxf.math import Vec2, Vec3
from job import detail_scale
from OCP.GeomAbs import GeomAbs_Cylinder
from section_choice import (
    Cut,
    best_bundle,
    cut_lines,
    find_cuts,
    match,
    pair_in_section,
    slot_proofs,
    source_walls,
)
from section_visibility import bore_proofs, draw_rear, rear_curves, retained_edges
from witness_choices import section_details


def fits_section(lo, hi, scale, caption_y):
    return (
        (hi.x - lo.x) * scale <= 143.001
        and lo.y * scale >= 45.5
        and hi.y * scale <= caption_y - 10 + TOL
    )


def prepare_cut(shape, cut, size):
    """Project only shortlisted planes. The retained solid determines the sheet envelope."""
    if cut.rear is None:
        try:
            cut.rear = tuple(retained_edges(shape, cut, size))
        except (RuntimeError, ValueError) as exc:
            raise ValueError(f"剖切后可见轮廓投影失败。{exc}") from exc
    if not cut.rear:
        raise ValueError("剖切后未取得可见轮廓。")
    cut.height = cut.bounds().size.y * cut.parent.scale


def draw(doc, cut, scale, letter, cy, caption_y, lettering):
    if not cut.rear:
        raise ValueError("剖切后未核实保留实体，不能绘制剖视图。")
    parent, loops, o, x, y = cut.parent, cut.regions, cut.origin, cut.x, cut.y
    m = doc.modelspace()
    for name, w in (("SECTION", 50), ("CUT", 50), ("HATCH", 25)):
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"lineweight": w, "color": 7})
    lo, hi = cut.bounds()
    offset = Vec2(321, cy) / scale - lo.lerp(hi)
    if not fits_section(lo + offset, hi + offset, scale, caption_y):
        return None
    hatches, edges, outline = material(m, loops, offset, scale)
    expected = tuple(rear_curves(cut, edges))
    rear = draw_rear(m, expected, offset)

    def caption(text, point):
        return m.add_text(
            text, dxfattribs={"layer": "TEXT", "height": 4 / scale, "style": "NUM"}
        ).set_placement(point, align=TextEntityAlignment.MIDDLE_CENTER)

    label = caption(f"{letter}—{letter}", Vec2(321, caption_y) / scale)
    vertical = cut.vertical or abs(y.dot(parent.geo["screen_up"])) > 1 - 1e-9
    j = int(vertical)
    at = parent.point(o)[1 - j]
    across, look = (Vec2(0, 1), Vec2(1, 0)) if j else (Vec2(1, 0), Vec2(0, 1))
    # Slot centre witnesses remain on the true-shape view. Leave its first
    # two dimension rows clear where a cutting symbol would obscure them.
    setback = 26 if cut.slots and not cut.features and parent.name == "front" else 6
    marks = []
    setbacks = [6, 6] if j else getattr(parent, "mark_setback", [setback, setback])
    for side, station, distance in zip((-1, 1), (parent.lo[j], parent.hi[j]), setbacks, strict=True):
        tip = across * (station + side * distance / scale) + look * at
        shaft = tip - look * (7 / scale)
        step = across * (side / scale)
        stroke = m.add_line(tip - step * 3, tip + step * 6, dxfattribs={"layer": "CUT"})
        arrow = m.add_line(shaft, tip, dxfattribs={"layer": "CUT"})
        base = tip - look * (4 / scale)
        head = m.add_solid(
            [tip, base + across * (0.65 / scale), base - across * (0.65 / scale)], dxfattribs={"layer": "CUT"}
        )
        key = caption(letter, tip + step * (4.5 if lettering < 0 else 3) + look * (lettering / scale))
        marks.append([e.dxf.handle for e in (stroke, arrow, head, key)])
    p, q = lo + offset, hi + offset
    result = SimpleNamespace(
        name="section_" + letter,
        rear_curves=expected,
        lo=p,
        hi=q,
        origin=offset,
        scale=scale,
        bounds=[c * scale for c in (*p, *q)],
    )
    result.evidence = {
        "id": f"{letter}-{letter}",
        "kind": "section_view",
        "caption": label.dxf.handle,
        "cut_marks": marks,
        "vertical": vertical,
        "mark_setback_mm": setbacks,
        "rear_visible": rear,
        "parent": parent.name,
        "cut_orientation": "vertical" if vertical else "horizontal",
        "origin_3d": list(o),
        "normal_toward_viewer": list(x.cross(y)),
        "screen_right": list(x),
        "screen_up": list(y),
        "offset_mm": list(offset),
        "scale": scale,
        "material_area_mm2": sum(region.area for region in loops),
        "hatches": hatches,
        "outline": outline,
        "regions": [region.report() for region in loops],
    }
    result.edges = edges
    return result


def verified_cylinder(faces, o, direction, d):
    for i, _, surf, _ in faces:
        if surf.GetType() != GeomAbs_Cylinder:
            continue
        axis = surf.Cylinder().Axis()
        unit = Vec3(axis.Direction().Coord())
        if (
            abs(2 * surf.Cylinder().Radius() - d) < TOL
            and abs(direction.dot(unit)) > 1 - 1e-9
            and unit.cross(Vec3(axis.Location().Coord()) - o).magnitude < TOL
        ):
            return i
    return None


def mark_pair(select, v, pair, j, side, old, cylinder):
    def point(edge):
        h, a, b = edge
        return h, "start" if side * (a[1 - j] - b[1 - j]) > 0 else "end"

    result = select.linear(
        v,
        old["feature"],
        j,
        point(pair[0]),
        point(pair[1]),
        side,
        expected=old["expected_mm"],
        true_diameter=True,
        cylinder_face=cylinder,
        count=old.get("count", 1),
        sources=old["sources"],
    )
    if result:
        result["plan_hints"] = old["plan_hints"]
        if old.get("equally_spaced"):
            result["equally_spaced"] = True
    return result


def axial_dimensions(select, sec, faces, o, x, old, holes):
    # An axial section may reveal a bore hidden behind a shoulder in the end view.
    # Keep a full external diameter on the uncut silhouette when both lines agree.
    front = select.views["front"]
    center = front.point(o)
    edges = [
        (e.dxf.handle, Vec2(e.dxf.start) - center, Vec2(e.dxf.end) - center)
        for e in front.edges
        if e.dxftype() == "LINE"
    ]
    for i, _, surf, _ in faces:
        if surf.GetType() != GeomAbs_Cylinder:
            continue
        dia = surf.Cylinder().Radius() * 2
        if not any(abs(d["expected_mm"] - dia) < TOL for d in old):
            old.append(
                {
                    "feature": f"轴向圆柱 {i}",
                    "expected_mm": dia,
                    "sources": [f"cylinder/{i}"],
                    "plan_hints": [],
                }
            )
    for d in old:
        dia = d["expected_mm"]
        cylinder = verified_cylinder(faces, o, x, dia)
        pair = pair_in_section(sec.edges, 1, 0, dia)
        if not pair or cylinder is None:
            select.gaps.append(d["feature"] + " 轴截面未核实两侧真径")
            continue
        spans = [p.x for p in pair[0][1:]]
        visible = pair_in_section(edges, 1, 0, dia, spans)
        if visible:
            mark_pair(select, front, visible, 1, 1, d, cylinder)
        else:
            side = -1 if sum(spans) / 2 + sec.origin.x < sec.lo.lerp(sec.hi).x else 1
            mark_pair(select, sec, pair, 1, side, d, cylinder)
    for row in holes:
        p = row["parameters"]
        direction = Vec3(p["axis"]).dot(x)
        entry = (Vec3(p["location"]) - o).dot(x)
        if abs(abs(direction) - 1) > TOL:
            select.gaps.append(row["id"] + " 孔轴和轴向断面不一致")
            continue
        cb = p.get("cbore")
        for part, title, side in ((cb, "沉孔深", 1), (p, "孔深", -1)):
            if not part or (part is p and p["bottom"] == "through"):
                continue
            start = entry + direction * (cb["depth"] if cb and part is p else 0.0)
            depth = part["depth"]
            pair = pair_in_section(sec.edges, 1, 0, part["diameter"], [start, start + direction * depth])
            if not pair or (part is p and p["bottom"] != "flat"):
                select.gaps.append(row["id"] + " " + title + "需复核端面与孔底")
                continue
            h = pair[1 if side > 0 else 0][0]
            select.linear(
                sec,
                row["id"] + " " + title,
                0,
                (h, "start"),
                (h, "end"),
                side,
                expected=depth,
                sources=[row["id"]],
            )


def concentric_rim(select, records, faces):
    """A flat or notch on a hub need not invalidate an intact cylindrical flange."""
    if len(select.hole_groups) != 1 or len(select.hole_groups[0]) != 1:
        return
    hole, front, center, bore = select.hole_groups[0][0]
    if front.name != "front" or "_bore_axis" not in hole or sum(map(len, select.located.values())) != 1:
        return
    d = front.hi.x - front.lo.x
    rim = front.circle(center, d)
    if not rim or rim.dxf.center.distance(bore.dxf.center) > TOL:
        return
    if abs(front.hi.y - front.lo.y - d) > TOL or center.distance(front.lo.lerp(front.hi)) > TOL:
        return
    if any(p.distance(center) > d / 2 + TOL for p, _, _ in front.points):
        return
    side = select.views["left"]
    origin = Vec3(hole["parameters"]["location"])
    at = side.point(origin)
    lines = [(e.dxf.handle, Vec2(e.dxf.start) - at, Vec2(e.dxf.end) - at)
             for e in side.edges if e.dxftype() == "LINE"]
    pair = pair_in_section(lines, 1, 0, d)
    if not pair:
        return
    # In the left view the cylinder axis is horizontal. Resolve both silhouettes
    # back to the turned step, including their endpoints and midpoints.
    axial = Vec3(side.geo["screen_right"])
    radial = Vec3(side.geo["normal_toward_viewer"]).cross(axial)
    swapped = [(h, Vec2(a.y, a.x), Vec2(b.y, b.x)) for h, a, b in pair]
    for step in records:
        if step["family"] != "turned_steps" or abs(step["parameters"]["diameter"] - d) > TOL:
            continue
        patches = [faces[i] for i in step["faces"] if 0 <= i < len(faces)]
        walls = source_walls(patches, swapped, origin, radial, axial, 0, d, exterior=True)
        if walls:
            old = {"feature": "外形 直径", "expected_mm": d, "sources": [step["id"]], "plan_hints": []}
            spec = mark_pair(select, side, pair, 1, 1, old, walls[0])
            if spec:
                spec.update(rim_circle=rim.dxf.handle, bore_circle=bore.dxf.handle, cylinder_faces=walls)
                select.items[:] = [i for i in select.items if i["feature"] not in ("外形 X", "外形 Y")]
            return


def centerline(select, a, b):
    select.doc.modelspace().add_line(
        a, b, dxfattribs={"layer": "CENTER", "ltscale": select.doc.dimstyles.get("GBT").dxf.dimscale}
    )


def section_axes(select, sec, cut):
    o, x, y = cut.origin, cut.x, cut.y
    on_plane = {}
    bores = {proof["hole"]: proof["parts"] for proof in sec.evidence["bores"]}
    for item in cut.features:
        p = item["parameters"]
        pos = Vec3(p["location"]) - o
        if abs(pos.dot(x.cross(y))) < TOL:
            on_plane[item["id"]] = item
            across, along = (y, x) if cut.vertical else (x, y)
            col = pos.dot(across)
            limits = [(Vec3(q) - o).dot(along) for part in bores.get(item["id"], []) for q in part["ends_3d"]]
            # A short flange bore does not run the full length of a rear boss.
            if not limits:
                continue
            lo, hi = min(limits), max(limits)
            a, b = lo - 2 / sec.scale, hi + 2 / sec.scale
            if cut.vertical:
                centerline(select, sec.origin + Vec2(a, col), sec.origin + Vec2(b, col))
            else:
                centerline(select, sec.origin + Vec2(col, a), sec.origin + Vec2(col, b))
    return on_plane


def depth_label(doc, result, depth, counter):
    # Arial lacks the counterbore/depth glyphs. Keep a normal depth dimension without these glyphs.
    face = fonts.get_font_face("seguisym.ttf")
    cmap = fonts.font_manager.get_ttf_font(fonts.find_font_file_name(face)).getBestCmap()
    if not all(ord(c) in cmap for c in "⌴Ø↧×.0123456789"):
        return False
    if "SYMBOL" not in doc.styles:
        doc.styles.new("SYMBOL", dxfattribs={"font": face.filename})
    result.update(depth_mm=depth, counterbore=counter)
    return True


def mark_local_bores(select, local, pending, holes):
    """Use the clipped section walls if a bore has no labelled full section."""
    parameters = {r["id"]: r["parameters"] for r in holes}
    for section in local:
        view = select.views[section["parent"]]
        for bore in section["bores"]:
            key = bore["hole"]
            p = parameters[key]
            along = Vec3(p["axis"])
            j = int(abs(along.dot(view.geo["screen_right"])) > 0.5)
            direction = along.dot(view.geo["screen_right" if j else "screen_up"])
            for part in bore["parts"]:
                for d in pending[:]:
                    if key not in d["sources"] or abs(d["expected_mm"] - part["diameter_mm"]) > TOL:
                        continue
                    pair = []
                    for handle in part["walls"]:
                        line = select.doc.entitydb[handle].dxf
                        pair.append((handle, Vec2(line.start), Vec2(line.end)))
                    side = -1 if direction > 0 else 1
                    item = mark_pair(select, view, pair, j, side, d, part["cylinder_face"])
                    if item:
                        item["witness_id"] = key
                        pending.remove(d)
                        seat = d["feature"].endswith("沉孔直径")
                        if seat or p["bottom"] == "flat":
                            depth = pair[0][1].distance(pair[0][2])
                            if not depth_label(select.doc, item, depth, seat):
                                select.gaps.append(key + " 局部剖视需核孔深")


def mark_bores(select, sec, faces, cut, old, stacked, later, bottom):
    o, x, y = cut.origin, cut.x, cut.y
    j = int(cut.vertical)
    edges = sec.edges
    if j:
        x, y = y, x
        edges = [(h, Vec2(a.y, a.x), Vec2(b.y, b.x)) for h, a, b in edges]
    on_plane = section_axes(select, sec, cut)
    used_walls = set()
    for d in old[:]:
        if d["feature"].endswith("沉孔直径") and later.intersection(d["sources"]):
            continue  # Use another proven row rather than crowd two callouts over one bore.
        # Use opposite members of a repeated row for the bore and its seat.
        keys = [k for k in d["sources"] if k in on_plane]
        keys.sort(
            key=lambda k: Vec3(on_plane[k]["parameters"]["location"]).dot(x),
            reverse=d["feature"].endswith("沉孔直径"),
        )
        for key in keys:
            feature = on_plane[key]
            matched = match(edges, faces, feature, o, x, y, d["expected_mm"])
            if matched and frozenset(wall[0] for wall in matched[0]) not in used_walls:
                break
        else:
            continue
        pair, cylinder, wall_proof = matched
        if j:
            pair = [(h, Vec2(a.y, a.x), Vec2(b.y, b.x)) for h, a, b in pair]
        p = feature["parameters"]
        center = (Vec3(p["location"]) - o).dot(x)
        cb = p.get("cbore")
        is_counter = cb and abs(cb["diameter"] - d["expected_mm"]) < TOL
        direction = 1 if Vec3(p["axis"]).dot(y) > 0 else -1
        depth = abs(pair[0][2][1 - j] - pair[0][1][1 - j])
        # On a shared seat and through bore, extend each dimension out of its
        # own opening if a full 10 mm lane plus clearance fits below this row.
        split = cb and len(keys) == 1 and not j and sec.bounds[1] - bottom >= 12
        side = -direction if is_counter or p["bottom"] != "through" else direction
        if stacked and not split:
            side = 1
        if not stacked and p["bottom"] != "through" and not cb:
            # A boss on the other side should not force a long extension across the whole view.
            a, b = sorted(pt[1 - j] + sec.origin[1 - j] for pt in pair[0][1:])
            side = -1 if a - sec.lo[1 - j] < sec.hi[1 - j] - b else 1
        result = mark_pair(select, sec, pair, j, side, d, cylinder)
        if not result:
            continue
        used_walls.add(frozenset(wall[0] for wall in pair))
        result["witness_id"] = feature["id"]
        old.remove(d)
        if wall_proof and not wall_proof["dimensioned_depth"]:
            result["through_wall_check"] = wall_proof
            select.gaps.append(feature["id"] + " 两侧孔壁已核，实际轴向跨度与深度提示不同，仅标直径")
        elif wall_proof:
            result["bore_wall_check"] = wall_proof
        if (is_counter or (not cb and p["bottom"] == "flat")) and depth_label(
            select.doc, result, depth, is_counter
        ):
            continue
        if not is_counter and p["bottom"] not in ("flat", "through"):
            select.gaps.append(feature["id"] + " 非平底孔总深需确认")
        if is_counter or p["bottom"] in ("flat", "drill_point"):
            side = -1 if center + sec.origin[j] < sec.lo.lerp(sec.hi)[j] else 1
            h = pair[0 if side < 0 else 1][0]
            select.linear(
                sec,
                feature["id"] + (" 沉孔深" if is_counter else " 孔壁直段"),
                1 - j,
                (h, "start"),
                (h, "end"),
                side,
                expected=depth,
                parameters=("counterbore.depth", "bore.depth"),
                sources=d["sources"],
            )


def plan_sections(select, shape, faces, axial, old, holes, path):
    """Measure cut planes before adding references or dimensions."""
    front = select.views["front"]
    size = 4 * max((v.hi - v.lo).magnitude for v in select.views.values())

    def prepare(cut):
        prepare_cut(shape, cut, size)

    if axial or path:
        parent = select.views["top"]
        x = Vec3(front.geo["screen_right"])
        y = Vec3(front.geo["screen_up"])
        o = (
            Vec3(path["ends"][0]["center"])
            if path
            else next(
                Vec3(s.Cylinder().Location().Coord())
                for _, _, s, _ in faces
                if s.GetType() == GeomAbs_Cylinder
            )
        )
        if path and (
            abs(Vec3(path["ends"][0]["axis"]).dot(x)) < 1 - TOL
            or any(abs((Vec3(p) - o).dot(x.cross(y))) > TOL for seg in path["segments"] for p in seg["ends"])
            or any(abs(Vec3(b["normal"]).dot(x.cross(y))) < 1 - TOL for b in path["bends"])
        ):
            return [], []
        loops = plane_regions(shape, o, x, y, size)
        main = [Cut(parent, o, x, y, loops, tuple(holes))] if loops else []
        for cut in main:
            prepare(cut)
        more = []
    else:
        options = find_cuts(select, shape, faces, old, size)
        # Only compute a second hidden-line projection for shortlisted planes.
        # If a rear boss grows the envelope, recheck that both sections fit.
        while True:
            main = best_bundle(options, old, front.scale)
            pending = [c for c in main if c.rear is None]
            if not pending:
                break
            for cut in pending:
                prepare(cut)
        covered = set().union(*(cut.proven for cut in main))
        rest = [c for c in options if all(c is not chosen for chosen in main)]
        more = best_bundle(rest, old, front.scale, detail=True, covered=covered)
        for cut in more:
            if cut.rear is None:
                prepare(cut)
        if len(main) == 2 and len(more) == 1 and len(old) > 1:
            # Keep a single section with concentric bore and seat dimensions
            # clear on both sides if it proves every requested diameter.
            for center, other in (main, main[::-1]):
                pair = [other, more[0]]
                if len(center.proven) != len(old) or other.parent is not more[0].parent:
                    continue
                parent = other.parent
                spacing = abs((other.origin - more[0].origin).dot(parent.geo["screen_up"]))
                if spacing * detail_scale(*(parent.hi - parent.lo), pair) >= 17:
                    main, more = [center], sorted(pair, key=lambda c: -parent.point(c.origin).y)
                    break
        if len(options) == 5 and len(main) + len(more) < 5 and all(c.parent is front for c in options):
            # Interleave nearby rows between sheets. Five distinct stations can
            # then be shown with full-size arrows and no clipped cutting marks.
            ordered = sorted(options, key=lambda c: -front.point(c.origin).y)
            for cut in ordered:
                if cut.rear is None:
                    prepare(cut)
            for a in combinations(ordered, 2):
                if max(c.height for c in a) > 36.01 or min(c.height for c in a) > 24.01:
                    continue
                b = [c for c in ordered if all(c is not chosen for chosen in a)]
                scale = detail_scale(*(front.hi - front.lo), b)
                if scale >= front.scale and all(
                    (front.point(c.origin).y - front.point(d.origin).y) * s >= 17
                    for batch, s in ((a, front.scale), (b, scale))
                    for c, d in pairwise(batch)
                ):
                    main, more = sorted(a, key=lambda c: c.height > 24.01), b
                    break
        if len(more) == 2:
            # On thin plates a third size can fit without reducing the scale
            # of either existing section. Check mark clearance on that page.
            parent = more[0].parent
            span = parent.hi - parent.lo
            scale = detail_scale(*span, more)
            shown = covered.union(*(c.proven for c in more))
            for cut in rest:
                if cut.parent is not parent or not cut.proven - shown:
                    continue
                group = more + [cut]
                if any(
                    abs(parent.point(a.origin).y - parent.point(b.origin).y) * scale < 15.5
                    for a, b in combinations(group, 2)
                ):
                    continue
                if cut.rear is None:
                    prepare(cut)
                if detail_scale(*span, group) == scale:
                    more = sorted(group, key=lambda c: -parent.point(c.origin).y)
                    break
        # A third thin row with no new dimensions fits below the two labelled
        # rows. Check both the available sheet band and the marks on the parent.
        if (
            len(main) == 2
            and len(more) == 1
            and more[0].proven <= covered
            and select.views["left"].bounds[1] >= 158 - TOL
            and max(c.height for c in main + more) <= 16 + TOL
            and all(
                c.parent is not more[0].parent
                or abs((c.origin - more[0].origin).dot(c.parent.geo["screen_up"])) * front.scale >= 17
                for c in main
            )
        ):
            main.extend(more)
            more = []
    return main, more


def named_walls(proof, params):
    faces = [params.get("bore_faces") or []]
    if params.get("cbore"):
        faces.insert(0, params["cbore"].get("faces") or [])
    return len(faces) == len(proof["parts"]) and all(
        part["cylinder_face"] in indices for part, indices in zip(proof["parts"], faces, strict=True)
    )


def additional_cuts(select, shape, faces, missing, pending, *, named=False):
    """A hidden entrance need not have a visible circle to be cut through its real axis."""
    if not missing:
        return []
    views = [v for v in select.views.values() if hasattr(v, "geo")]
    size = 4 * max((v.hi - v.lo).magnitude for v in views)
    wanted = {key for d in pending for key in d["sources"]}
    limit = 3 if named else 2
    options = []

    def priority(group):
        return len(wanted.intersection(r["id"] for r in group)), len(group)

    def fit(bundle):
        first = bundle[0]
        scale = detail_scale(*(first.parent.hi - first.parent.lo), bundle)
        normal = first.x.cross(first.y)
        if any(abs((a.origin - b.origin).dot(normal)) * scale < 17 for a, b in combinations(bundle, 2)):
            return ()
        return (*priority([r for c in bundle for r in c.features]), scale, -len(bundle))

    def prepare(cut):
        if cut.rear is None:
            try:
                prepare_cut(shape, cut, size)
            except ValueError:
                # A failed optional plane is never eligible for a section sheet.
                cut.rear = ()
        return bool(cut.rear)

    for parent in views:
        axis = Vec3(parent.geo["normal_toward_viewer"])
        rows = [r for r in missing if axis.cross(r["parameters"]["axis"]).magnitude < TOL]
        if not rows:
            continue
        right, up = (Vec3(parent.geo[k]) for k in ("screen_right", "screen_up"))
        for vertical, x, y in ((False, right, axis), (True, axis, up)):
            normal = x.cross(y)
            stations = group_stations(rows, lambda r, n=normal: Vec3(r["parameters"]["location"]).dot(n))

            # Test actual material and walls on the busiest stations first.
            cuts = []
            for group in sorted(stations.values(), key=priority, reverse=True)[:limit]:
                o = Vec3(group[0]["parameters"]["location"])
                loops = plane_regions(shape, o, x, y, size)
                if not loops:
                    continue
                cut = Cut(parent, o, x, y, loops, tuple(group), vertical=vertical)
                proofs = bore_proofs(cut, cut_lines(loops), faces, vertical)
                if named:
                    # Require both the real walls and their original STEP face IDs on a new check sheet.
                    params = {r["id"]: r["parameters"] for r in group}
                    proofs = [b for b in proofs if named_walls(b, params[b["hole"]])]
                hits = {b["hole"] for b in proofs}
                if not hits:
                    continue
                cut.features = tuple(r for r in group if r["id"] in hits)
                cut.height = cut.bounds().size.y * parent.scale
                if named or prepare(cut):
                    cuts.append(cut)
            for n in range(1, limit + 1):
                for bundle in combinations(cuts, n):
                    if score := fit(bundle):
                        options.append((score, bundle))

    # Rear geometry can only enlarge a section's bounds. Use the initial
    # score as an upper bound and run exact retained-solid HLR before acceptance.
    best, rank = [], ()
    for upper, bundle in sorted(options, key=lambda item: item[0], reverse=True):
        if upper <= rank:
            break
        if all(prepare(cut) for cut in bundle) and (score := fit(bundle)) > rank:
            best, rank = list(bundle), score
    return best


def letter_offset(select, cut, cuts):
    """Leave room for horizontal witness lines without moving the cutting plane."""
    parent = cut.parent
    if cut.vertical:
        return 4.5
    at = parent.point(cut.origin).y
    if any(
        other.parent is parent and 0 < (at - parent.point(other.origin).y) * parent.scale < 16
        for other in cuts
    ):
        return 4.5
    levels = [
        (p.y - at) * parent.scale
        for d in select.items
        if d["view"] == parent.name and d["kind"] == "vertical"
        for p in support(select.doc, d)[0]
    ]

    def conflicts(dy):
        return sum(abs(y - dy) < 3.5 for y in levels)

    return -4.5 if conflicts(-4.5) < conflicts(4.5) else 4.5


def draw_sections(select, cuts, old, faces, axial, holes, start=0, path=None, *, supplement=False):
    letters = "ABCDEFGHK"[start:]
    locations = [(87, 129)] if len(cuts) == 1 else [(110, 142), (60, 92)]
    thin = (
        len(cuts) == 2
        and max(c.height for c in cuts) <= 18
        and any(h["parameters"].get("cbore") for c in cuts for h in c.features)
    )
    if path or (not supplement and len(cuts) == 1 and cuts[0].height > 56):
        locations = [(94, 145)]
    elif supplement:
        locations = {
            1: [(151, 257)],
            2: [(202, 257), (99, 149)],
            3: [(214, 257), (146, 184), (69, 111)],
        }[len(cuts)]
    elif len(cuts) == 3:
        locations = [(126.5, 154), (85.5, 113), (54, 72)]
    elif thin:
        # Keep a lane on each side for a bore and a seat on opposite ends.
        locations = [(117, 142), (67, 92)]
    elif len(cuts) == 2 and cuts[1].height > 24.01:
        locations = [(122, 154), (66, 104)]
    elif len(cuts) == 2 and cuts[1].height > 18:
        locations = [(116, 148), (60, 97)]
    elif len(cuts) == 2:
        # A pair of wall dimensions needs space both above and below the cut.
        # Keep at least 10 mm to the upper ruler and 4 mm to its caption.
        for i, cut in enumerate(cuts):
            if any(row["parameters"].get("cbore") for row in cut.features):
                cy, caption = locations[i]
                half = cut.height / 2
                lower = (97.5, 48.5)[i] + 10 + half
                locations[i] = (max(cy, min(lower, caption - 14 - half)), caption)
    sections = []

    for i, (cut, letter, loc) in enumerate(zip(cuts, letters[: len(cuts)], locations, strict=True), 1):
        parent, o, x = cut.parent, cut.origin, cut.x
        sec = draw(select.doc, cut, parent.scale, letter, *loc, letter_offset(select, cut, cuts))
        if not sec:
            select.gaps.append(f"{letter}—{letter} 剖视超出排版区域，需调整比例或图幅")
            continue
        select.views[sec.name] = sec
        sec.evidence["bores"] = bore_proofs(cut, sec.edges, faces, axial or cut.vertical)
        sec.evidence["slots"] = slot_proofs(cut, sec.edges)
        sections.append(sec.evidence)
        if path:
            sec.evidence["bores"].extend(bore_proofs(cut, sec.edges, faces, True))
            area = 2 * path["wall_mm"] * path["length_mm"]
            if (
                len(sec.evidence["bores"]) >= 2
                and len(cut.regions) == 2
                and abs(area - sec.evidence["material_area_mm2"]) <= area * 1e-7
            ):
                sec.evidence["tube_profile"] = {"wall_area_mm2": area}
            else:
                select.gaps.append("弯管纵剖未核实两端孔壁与整段壁厚，保留内部投影")
            front = select.views["front"]
            select.tube_path(front, path, section_offset=sec.origin - front.point(o))
            axial_dimensions(select, sec, faces, o, x, old, [])
            break
        if axial:
            centerline(
                select, (sec.lo.x - 2 / sec.scale, sec.origin.y), (sec.hi.x + 2 / sec.scale, sec.origin.y)
            )
            axial_dimensions(select, sec, faces, o, x, old, holes)
            section_details(select, sec, faces, o, x)
            break
        later = {r["id"] for c in cuts[i:] for r in c.features} if len(cuts) == 2 else set()
        bottom = locations[i][1] + 5 if i < len(cuts) else 46
        mark_bores(select, sec, faces, cut, old, len(cuts) > 1 and not supplement and not thin, later, bottom)
    return sections
