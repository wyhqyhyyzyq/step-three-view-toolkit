"""True removed sections through measured axes. No projection line is used as a cut."""

from __future__ import annotations

from types import SimpleNamespace

from annotation import TOL
from ezdxf.enums import TextEntityAlignment
from ezdxf.math import Vec2, Vec3
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_FACE, TopAbs_WIRE
from OCP.TopoDS import TopoDS
from project_step import shapes
from shapely.geometry import Polygon


def plane_regions(shape, o, x, y, size):
    plane = gp_Pln(gp_Ax3(gp_Pnt(*o), gp_Dir(*x.cross(y)), gp_Dir(*x)))
    surface = BRepBuilderAPI_MakeFace(plane, -size, size, -size, size).Face()
    common = BRepAlgoAPI_Common(shape, surface)
    if not common.IsDone():
        return []
    loops = []
    for f in shapes(common.Shape(), TopAbs_FACE):
        wires = shapes(f, TopAbs_WIRE)
        if len(wires) != 1:
            return []
        walk = BRepTools_WireExplorer(TopoDS.Wire(wires[0]), TopoDS.Face(f))
        pts = []
        while walk.More():
            if BRepAdaptor_Curve(walk.Current()).GetType() != GeomAbs_Line:
                return []
            p = Vec3(BRep_Tool.Pnt_s(walk.CurrentVertex()).Coord()) - o
            pts.append(Vec2(p.dot(x), p.dot(y)))
            walk.Next()
        if len(pts) < 3 or not Polygon(pts).is_valid:
            return []
        loops.append(pts)
    return loops


def draw(doc, parent, loops, o, x, y, scale, letter, cy, caption_y):
    m = doc.modelspace()
    for name, w in (("SECTION", 50), ("CUT", 50), ("HATCH", 25)):
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"lineweight": w, "color": 7})
    pts = [p for loop in loops for p in loop]
    lo, hi = [Vec2(f(p.x for p in pts), f(p.y for p in pts)) for f in (min, max)]
    offset = Vec2(321, cy) / scale - lo.lerp(hi)
    if (hi.x - lo.x) * scale > 143 or (hi.y - lo.y) * scale > 56:
        return None
    edges = []
    hatches = []
    for loop in loops:
        hatch = m.add_hatch(dxfattribs={"layer": "HATCH", "color": 7})
        hatch.set_pattern_fill("ANSI31", scale=0.8 / scale, color=7)
        hatch.paths.add_polyline_path([p + offset for p in loop], is_closed=True)
        hatches.append(hatch.dxf.handle)
        for start, end in zip(loop, loop[1:] + loop[:1]):
            e = m.add_line(start + offset, end + offset, dxfattribs={"layer": "SECTION"})
            edges.append((e.dxf.handle, start, end))

    def caption(text, point):
        return m.add_text(
            text, dxfattribs={"layer": "TEXT", "height": 4 / scale, "style": "NUM"}
        ).set_placement(point, align=TextEntityAlignment.MIDDLE_CENTER)

    caption(f"{letter}-{letter}", Vec2(321, caption_y) / scale)
    at = parent.point(o).y
    for side, station in [(-1, parent.lo.x), (1, parent.hi.x)]:
        tip = Vec2(station + side * 6 / scale, at)
        shaft = tip - Vec2(0, 7 / scale)
        m.add_line(
            tip - Vec2(side * 3 / scale, 0), tip + Vec2(side * 6 / scale, 0), dxfattribs={"layer": "CUT"}
        )
        m.add_line(shaft, tip, dxfattribs={"layer": "CUT"})
        m.add_solid(
            [tip, tip + Vec2(0.65, -4) / scale, tip + Vec2(-0.65, -4) / scale], dxfattribs={"layer": "CUT"}
        )
        caption(letter, tip + Vec2(side * 3, 4.5) / scale)
    p, q = lo + offset, hi + offset
    result = SimpleNamespace(
        name="section_" + letter, lo=p, hi=q, origin=offset, scale=scale, bounds=[c * scale for c in (*p, *q)]
    )
    result.evidence = {
        "id": f"{letter}-{letter}",
        "parent": parent.name,
        "origin_3d": list(o),
        "normal_toward_viewer": list(x.cross(y)),
        "screen_right": list(x),
        "screen_up": list(y),
        "offset_mm": list(offset),
        "scale": scale,
        "material_area_mm2": sum(Polygon(loop).area for loop in loops),
        "hatches": hatches,
        "outline": [h for h, _, _ in edges],
    }
    result.edges = edges
    return result


def pair_in_section(section, j, center, d, along=None):
    # Find an opposing pair of material walls, not merely two points a diameter apart.
    def at(location):
        result = []
        for h, a, b in section.edges:
            if max(abs(p[j] - location) for p in (a, b)) < TOL:
                result.append((h, a, b))
        return result

    for h, a, b in at(center - d / 2):
        for k, c, e in at(center + d / 2):
            ends = sorted([a[1 - j], b[1 - j]])
            other = sorted([c[1 - j], e[1 - j]])
            if max(abs(u - v) for u, v in zip(ends, other)) > TOL:
                continue
            if along is not None and max(abs(u - v) for u, v in zip(ends, sorted(along))) > TOL:
                continue
            return (h, a, b), (k, c, e)
    return None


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

    before = len(select.items)
    select.linear(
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
    if len(select.items) > before:
        select.items[-1]["plan_hints"] = old["plan_hints"]


def axial_dimensions(select, sec, faces, o, x, old, holes):
    # An axial section may reveal a bore hidden behind a shoulder in the end view.
    # Keep a full external diameter on the uncut silhouette when both lines agree.
    front = select.views["front"]
    edges = []
    center = front.point(o)
    for e in front.edges:
        if e.dxftype() == "LINE":
            edges.append((e.dxf.handle, Vec2(e.dxf.start) - center, Vec2(e.dxf.end) - center))
    outside = SimpleNamespace(edges=edges)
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
        pair = pair_in_section(sec, 1, 0, dia)
        if not pair or cylinder is None:
            select.gaps.append(d["feature"] + " 轴截面未核实两侧真径")
            continue
        spans = [p.x for p in pair[0][1:]]
        visible = pair_in_section(outside, 1, 0, dia, spans)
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
            pair = pair_in_section(sec, 1, 0, part["diameter"], [start, start + direction * depth])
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


def cut_origins(candidates, old):
    # Prefer the cut that actually covers the most remaining diameter groups.
    pending = {key for d in old for key in d["sources"]}
    while pending:
        stations = [i for i in candidates if i[0]["id"] in pending]
        if not stations:
            return

        def rank(i):
            p = i[0]["parameters"]
            on_plane = {item[0]["id"] for item in candidates if abs(item[2].y - i[2].y) < TOL}
            return (
                bool(p.get("cbore")),
                p["bottom"] != "through",
                sum(bool(on_plane.intersection(d["sources"])) for d in old),
                len(on_plane),
                i[2].y,
            )

        target = max(stations, key=rank)
        yield Vec3(target[0]["parameters"]["location"])
        on_plane = {i[0]["id"] for i in candidates if abs(i[2].y - target[2].y) < TOL}
        for d in old:
            if on_plane.intersection(d["sources"]):
                pending.difference_update(d["sources"])


def supplement(select, shape, faces, axial, holes):
    """Draw verified removed sections. Never leave a duplicate diameter on the circle."""
    front = select.views["front"]
    top = select.views["top"]
    old = [r for r in select.items if r["kind"] == "diameter"]
    if axial:
        parent = top
        x = Vec3(front.geo["screen_right"])
        y = Vec3(front.geo["screen_up"])
        origins = [
            next(
                Vec3(s.Cylinder().Location().Coord())
                for _, _, s, _ in faces
                if s.GetType() == GeomAbs_Cylinder
            )
        ]
    else:
        groups = select.hole_groups
        if not groups:
            return []
        # A fixed view choice can put a bore entrance in the top or left view.
        parent = max(
            select.views.values(),
            key=lambda v: sum(
                1
                + int(bool(g[0][0]["parameters"].get("cbore")))
                + int(g[0][0]["parameters"]["bottom"] != "through")
                for g in groups
                if g[0][1] is v
            ),
        )
        x = Vec3(parent.geo["screen_right"])
        y = Vec3(parent.geo["normal_toward_viewer"])
        candidates = [i for group in groups for i in group if i[1] is parent]
        origins = cut_origins(candidates, old)
    size = 4 * max((v.hi - v.lo).magnitude for v in select.views.values())
    cuts = []
    for o in origins:
        # Stacked cuts must leave room both for the cut symbols and the dimensions.
        if cuts and abs(parent.point(o).y - parent.point(cuts[0][0]).y) * front.scale < 17:
            continue
        loops = plane_regions(shape, o, x, y, size)
        if loops:
            extent = [p for loop in loops for p in loop]
            if (max(p.x for p in extent) - min(p.x for p in extent)) * front.scale > 143:
                continue
            height = (max(p.y for p in extent) - min(p.y for p in extent)) * front.scale
            if height > 56 or (cuts and height > 24.01):
                continue
            cuts.append((o, loops))
            if height > 24.01:
                break
        if len(cuts) == 2:
            break
    if not cuts:
        return []
    cuts.sort(key=lambda item: parent.point(item[0]).y, reverse=True)
    locations = [("A", 87, 129)] if len(cuts) == 1 else [("A", 110, 142), ("B", 60, 92)]
    sections = []
    m = select.doc.modelspace()

    def axis(a, b):
        m.add_line(a, b, dxfattribs={"layer": "CENTER", "ltscale": 1 / front.scale})

    for (o, loops), loc in zip(cuts, locations, strict=True):
        sec = draw(select.doc, parent, loops, o, x, y, front.scale, *loc)
        if not sec:
            continue
        select.views[sec.name] = sec
        sections.append(sec.evidence)
        if axial:
            axis((sec.lo.x - 2 / sec.scale, sec.origin.y), (sec.hi.x + 2 / sec.scale, sec.origin.y))
            axial_dimensions(select, sec, faces, o, x, old, holes)
            break
        on_plane = {}
        for item in candidates:
            pos = Vec3(item[0]["parameters"]["location"]) - o
            if abs(pos.dot(x.cross(y))) < TOL:
                on_plane[item[0]["id"]] = item[0]
                col = sec.origin.x + pos.dot(x)
                axis((col, sec.lo.y - 2 / sec.scale), (col, sec.hi.y + 2 / sec.scale))
        for d in old[:]:
            feature = next((on_plane[key] for key in d["sources"] if key in on_plane), None)
            if feature is None:
                continue
            p = feature["parameters"]
            pos = Vec3(p["location"]) - o
            center, entry = pos.dot(x), pos.dot(y)
            cb = p.get("cbore")
            dia = d["expected_mm"]
            is_counter = cb and abs(cb["diameter"] - dia) < TOL
            direction = 1 if Vec3(p["axis"]).dot(y) > 0 else -1
            start = entry + (cb["depth"] * direction if cb and not is_counter else 0)
            depth = cb["depth"] if is_counter else p["depth"]
            pair = pair_in_section(sec, 0, center, dia, [start, start + direction * depth])
            cylinder = verified_cylinder(faces, Vec3(p["location"]), y, dia)
            if not pair or cylinder is None:
                select.gaps.append(d["feature"] + " 断面两壁、圆柱或深度不匹配")
                continue
            old.remove(d)
            side = (
                1 if len(cuts) > 1 else (-direction if is_counter or p["bottom"] != "through" else direction)
            )
            mark_pair(select, sec, pair, 0, side, d, cylinder)
            if is_counter or p["bottom"] == "flat":
                side = -1 if center + sec.origin.x < sec.lo.lerp(sec.hi).x else 1
                h = pair[0 if side < 0 else 1][0]
                select.linear(
                    sec,
                    feature["id"] + (" 沉孔深" if is_counter else " 孔深"),
                    1,
                    (h, "start"),
                    (h, "end"),
                    side,
                    expected=depth,
                    parameters=("counterbore.depth", "bore.depth"),
                    sources=d["sources"],
                )
            elif p["bottom"] != "through":
                select.gaps.append(feature["id"] + " 非平底孔总深需确认")
    if sections:
        select.items[:] = [r for r in select.items if r["kind"] != "diameter"]
        if not axial:
            for d in old:
                select.gaps.append(d["feature"] + " 未在可用断面中核实，需补充轴向视图")
    return sections
