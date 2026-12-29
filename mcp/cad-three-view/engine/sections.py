"""True removed sections through measured axes. No projection line is used as a cut."""

from __future__ import annotations

from types import SimpleNamespace

from annotation import TOL, support
from cut_regions import material, plane_regions
from ezdxf.enums import TextEntityAlignment
from ezdxf.fonts import fonts
from ezdxf.math import Vec2, Vec3
from OCP.GeomAbs import GeomAbs_Cylinder
from section_choice import Cut, find_cuts, match, pair_in_section
from witness_choices import section_details


def draw(doc, parent, loops, o, x, y, scale, letter, cy, caption_y, lettering):
    m = doc.modelspace()
    for name, w in (("SECTION", 50), ("CUT", 50), ("HATCH", 25)):
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"lineweight": w, "color": 7})
    pts = [p for loop in loops for p in loop]
    lo, hi = [Vec2(f(p.x for p in pts), f(p.y for p in pts)) for f in (min, max)]
    offset = Vec2(321, cy) / scale - lo.lerp(hi)
    if (hi.x - lo.x) * scale > 143.001 or (hi.y + offset.y) * scale > caption_y - 10:
        return None
    if (lo.y + offset.y) * scale < 45.5:
        return None
    hatches, edges, outline = material(m, loops, offset, scale)

    def caption(text, point):
        return m.add_text(
            text, dxfattribs={"layer": "TEXT", "height": 4 / scale, "style": "NUM"}
        ).set_placement(point, align=TextEntityAlignment.MIDDLE_CENTER)

    caption(f"{letter}-{letter}", Vec2(321, caption_y) / scale)
    vertical = abs(y.dot(parent.geo["screen_up"])) > 1 - 1e-9
    j = int(vertical)
    at = parent.point(o)[1 - j]
    along, arrow = (Vec2(0, 1), Vec2(1, 0)) if vertical else (Vec2(1, 0), Vec2(0, 1))
    for side, station in [(-1, parent.lo[j]), (1, parent.hi[j])]:
        tip = along * (station + side * 6 / scale) + arrow * at
        shaft = tip - arrow * (7 / scale)
        m.add_line(
            tip - along * (side * 3 / scale), tip + along * (side * 6 / scale), dxfattribs={"layer": "CUT"}
        )
        m.add_line(shaft, tip, dxfattribs={"layer": "CUT"})
        m.add_solid(
            [tip, tip + (along * 0.65 - arrow * 4) / scale, tip - (along * 0.65 + arrow * 4) / scale],
            dxfattribs={"layer": "CUT"},
        )
        delta = Vec2(4.5, side * 3) if vertical else Vec2(side * (4.5 if lettering < 0 else 3), lettering)
        caption(letter, tip + delta / scale)
    p, q = lo + offset, hi + offset
    result = SimpleNamespace(
        name="section_" + letter,
        lo=p,
        hi=q,
        origin=offset,
        scale=scale,
        bounds=[c * scale for c in (*p, *q)],
    )
    result.evidence = {
        "id": f"{letter}-{letter}",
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


def centerline(select, a, b):
    select.doc.modelspace().add_line(
        a, b, dxfattribs={"layer": "CENTER", "ltscale": select.doc.dimstyles.get("GBT").dxf.dimscale}
    )


def section_axes(select, sec, cut):
    o, x, y = cut.origin, cut.x, cut.y
    on_plane = {}
    for item in cut.features:
        p = item["parameters"]
        pos = Vec3(p["location"]) - o
        if abs(pos.dot(x.cross(y))) < TOL:
            on_plane[item["id"]] = item
            col = sec.origin.x + pos.dot(x)
            lo, hi = sec.lo.y, sec.hi.y
            # Stop the axis at the actual entry on a recessed face.
            entrance = sec.origin.y + pos.dot(y)
            if lo < entrance < hi and p["bottom"] != "through":
                if Vec3(p["axis"]).dot(y) > 0:
                    lo = entrance
                else:
                    hi = entrance
            centerline(select, (col, lo - 2 / sec.scale), (col, hi + 2 / sec.scale))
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


def mark_bores(select, sec, faces, cut, old, stacked):
    o, x, y = cut.origin, cut.x, cut.y
    on_plane = section_axes(select, sec, cut)
    for d in old[:]:
        # Use opposite members of a repeated row for the bore and its seat.
        keys = [k for k in d["sources"] if k in on_plane]
        keys.sort(
            key=lambda k: Vec3(on_plane[k]["parameters"]["location"]).dot(x),
            reverse=d["feature"].endswith("沉孔直径"),
        )
        for key in keys:
            feature = on_plane[key]
            matched = match(sec.edges, faces, feature, o, x, y, d["expected_mm"])
            if matched:
                break
        else:
            continue
        pair, cylinder, wall_proof = matched
        p = feature["parameters"]
        center = (Vec3(p["location"]) - o).dot(x)
        cb = p.get("cbore")
        is_counter = cb and abs(cb["diameter"] - d["expected_mm"]) < TOL
        direction = 1 if Vec3(p["axis"]).dot(y) > 0 else -1
        depth = abs(pair[0][2].y - pair[0][1].y)
        side = 1 if stacked else (-direction if is_counter or p["bottom"] != "through" else direction)
        if not stacked and p["bottom"] != "through" and not cb:
            # A boss on the other side should not force a long extension across the whole view.
            a, b = sorted(pt.y + sec.origin.y for pt in pair[0][1:])
            side = -1 if a - sec.lo.y < sec.hi.y - b else 1
        result = mark_pair(select, sec, pair, 0, side, d, cylinder)
        if not result:
            continue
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
            side = -1 if center + sec.origin.x < sec.lo.lerp(sec.hi).x else 1
            h = pair[0 if side < 0 else 1][0]
            select.linear(
                sec,
                feature["id"] + (" 沉孔深" if is_counter else " 孔壁直段"),
                1,
                (h, "start"),
                (h, "end"),
                side,
                expected=depth,
                parameters=("counterbore.depth", "bore.depth"),
                sources=d["sources"],
            )


def plan_sections(select, shape, faces, axial, old):
    """Measure cut planes before adding references or dimensions."""
    front = select.views["front"]
    size = 4 * max((v.hi - v.lo).magnitude for v in select.views.values())
    if axial:
        parent = select.views["top"]
        x = Vec3(front.geo["screen_right"])
        y = Vec3(front.geo["screen_up"])
        o = next(
            Vec3(s.Cylinder().Location().Coord()) for _, _, s, _ in faces if s.GetType() == GeomAbs_Cylinder
        )
        loops = plane_regions(shape, o, x, y, size)
        return ([Cut(parent, o, x, y, loops)] if loops else []), []
    main = find_cuts(select, shape, faces, old, size)
    covered = set().union(*(cut.proven for cut in main))
    pending = [d for i, d in enumerate(old) if i not in covered]
    more = find_cuts(select, shape, faces, pending, size, detail=True) if main and pending else []
    return main, more


def letter_offset(select, cut, cuts):
    """Leave room for horizontal witness lines without moving the cutting plane."""
    parent = cut.parent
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


def draw_sections(select, cuts, old, faces, axial, holes, start=0):
    letters = "ABCD"[start:]
    locations = [(87, 129)] if len(cuts) == 1 else [(110, 142), (60, 92)]
    thin = (
        len(cuts) == 2
        and max(c.height for c in cuts) <= 18
        and any(h["parameters"].get("cbore") for c in cuts for h in c.features)
    )
    if start:
        locations = [(151, 257)] if len(cuts) == 1 else [(202, 257), (99, 149)]
    elif thin:
        # Keep a lane on each side for a bore and a seat on opposite ends.
        locations = [(117, 142), (67, 92)]
    elif len(cuts) == 2 and cuts[1].height > 24.01:
        locations = [(122, 154), (66, 104)]
    sections = []

    for cut, letter, loc in zip(cuts, letters[: len(cuts)], locations, strict=True):
        parent, o, x, y, loops = cut.parent, cut.origin, cut.x, cut.y, cut.regions
        sec = draw(
            select.doc, parent, loops, o, x, y, parent.scale, letter, *loc, letter_offset(select, cut, cuts)
        )
        if not sec:
            continue
        select.views[sec.name] = sec
        sections.append(sec.evidence)
        if axial:
            centerline(
                select, (sec.lo.x - 2 / sec.scale, sec.origin.y), (sec.hi.x + 2 / sec.scale, sec.origin.y)
            )
            axial_dimensions(select, sec, faces, o, x, old, holes)
            section_details(select, sec, faces, o, x)
            break
        mark_bores(select, sec, faces, cut, old, len(cuts) > 1 and not start and not thin)
    return sections
