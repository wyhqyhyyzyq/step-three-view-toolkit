"""Local sections for isolated bores that do not lie on the labelled cutting planes."""

from math import pi, sin

from annotation import TOL
from cut_regions import material, plane_regions
from ezdxf.math import Vec2, Vec3
from placement import stroke
from section_choice import Cut, cut_lines
from section_visibility import bore_proofs, retained_edges, side_profile, uncovered
from shapely.geometry import LineString, Point, Polygon


def break_window(axis, radius, depth, blind, scale):
    # Thin freehand boundaries run entirely in stock. Through holes open
    # at both ends. A blind hole needs a continuous boundary below its floor.
    across = axis.orthogonal()
    half = radius + 2.6 / scale
    length = depth + (2.7 / scale if blind else 0)

    def wave(a, b):
        cycles = max(1, round((b - a).magnitude * scale / 9))
        step = (b - a).orthogonal().normalize(0.45 / scale)
        return [a.lerp(b, i / (cycles * 16)) + step * sin(pi * i / 8) for i in range(cycles * 16 + 1)]

    a, b = -across * half, across * half
    c, d = b + length * axis, a + length * axis
    right, left = wave(b, c), wave(d, a)
    if blind:
        waves = [right + wave(c, d)[1:] + left[1:]]
    else:
        waves = [right, left]
    return [pt for path in waves for pt in path], waves


def clear_window(doc, view, offset, window, waves, spans, profile):
    """Reject ambiguous breaks, including other features crossing the open area."""
    local = Polygon([tuple(pt) for pt in window])
    if not local.is_valid:
        return False
    at = offset - view.origin
    # Only the joins between waves are open to an exterior face.
    for path, other in zip(waves, waves[1:] + waves[:1], strict=True):
        if uncovered(path[-1] + at, other[0] + at, spans):
            return False
    inside = Polygon([tuple(pt + offset) for pt in window]).buffer(-TOL * 5)
    for c in view.geo["visible"] + view.geo["hidden"]:
        if c["type"] == "line":
            a, b = map(Vec2, c["points"])
            if not uncovered(a, b, profile) and c in view.geo["hidden"]:
                continue
        edge = stroke(doc.entitydb[c["dxf_handle"]], 1)
        if edge is not None and inside.intersects(edge):
            return False
    return True


def local_cut(shape, faces, select, view, row, size):
    p, scale = row["parameters"], view.scale
    o = Vec3(p["location"])
    offset = view.point(o)
    x, y = (Vec3(view.geo[name]) for name in ("screen_right", "screen_up"))
    axis = Vec3(p["axis"])
    along = Vec2(axis.dot(x), axis.dot(y))
    if abs(axis.dot(x.cross(y))) > TOL or min(abs(along.x), abs(along.y)) > TOL:
        return None
    cb = p.get("cbore")
    depth = p["depth"] + (cb["depth"] if cb else 0)
    radius = (cb or p)["diameter"] / 2
    if depth * scale < 5:
        return None
    # A second bore on this projection would make an unlabelled local plane ambiguous.
    for group in select.hole_groups:
        for other, _, _, _ in group:
            q = other["parameters"]
            if row["id"] == other["id"]:
                continue
            separation = abs((view.point(q["location"]) - offset).det(along))
            if separation < radius + (q.get("cbore") or q)["diameter"] / 2 + 3.2 / scale:
                return None
    blind = p["bottom"] == "flat"
    window, waves = break_window(along, radius, depth, blind, scale)
    loops = plane_regions(shape, o, x, y, size, window=window)
    if len(loops) != (1 if blind else 2) or any(r.voids for r in loops):
        return None
    cut = Cut(view, o, x, y, loops, (row,))
    swap = abs(along.x) > 0.5
    proof = bore_proofs(cut, cut_lines(loops), faces, swap)
    if not proof or not proof[0]["simple"]:
        return None
    # Subtract the verified cut walls, never a rounded depth times a diameter.
    expected = Polygon([tuple(pt) for pt in window]).area
    for part in proof[0]["parts"]:
        a, b = map(Vec3, part["ends_3d"])
        expected -= part["diameter_mm"] * a.distance(b)
    if abs(sum(r.area for r in loops) - expected) > TOL:
        return None
    profile = side_profile(view, proof[0])
    visible = [tuple(map(Vec2, c["points"])) for c in view.geo["visible"] if c["type"] == "line"]
    if not clear_window(select.doc, view, offset, window, waves, visible, profile):
        return None
    # Check the material left behind the plane. This conservative route only
    # accepts straight bore walls and already visible exterior edges.
    center = offset - view.origin
    interior = Polygon([tuple(pt) for pt in window]).buffer(-5 * TOL)
    try:
        curves = retained_edges(shape, cut, size)
        if not curves:
            return None
        for c in curves:
            if c["type"] != "line":
                return None
            a, b = c["points"]
            if interior.intersects(LineString([tuple(a), tuple(b)])) and uncovered(
                a + center, b + center, profile
            ):
                return None
    except (RuntimeError, ValueError):
        return None
    # Keep the kernel's hatch loop intact. Its wave boundaries are not solid edges.
    for region in loops:
        region.rim.segments = [
            seg
            for seg in region.rim.segments
            if seg[0] == "line" and interior.contains(Point(tuple(seg[1].lerp(seg[2]))))
        ]
    if not bore_proofs(cut, cut_lines(loops), faces, swap):
        return None
    model = select.doc.modelspace()
    # A local section can be the only viable cut on this sheet.
    for layer, weight in (("BREAK", 25), ("SECTION", 50), ("HATCH", 25)):
        if layer not in select.doc.layers:
            select.doc.layers.new(layer, dxfattribs={"lineweight": weight, "color": 7})
    # A local cut can be in a view with no position dimension referencing this axis.
    a, b = offset - along * (1.8 / scale), offset + along * (depth + 1.8 / scale)
    axes = [(Vec2(e.dxf.start), Vec2(e.dxf.end)) for e in model.query("LINE") if e.dxf.layer == "CENTER"]
    for start, end in uncovered(a, b, axes):
        model.add_line(start, end, dxfattribs={"layer": "CENTER", "ltscale": 1 / scale})
    breaks = [
        model.add_lwpolyline([pt + offset for pt in wave], dxfattribs={"layer": "BREAK"}).dxf.handle
        for wave in waves
    ]
    hatches, edges, outline = material(model, loops, offset, scale)
    return {
        "id": "local/" + row["id"],
        "kind": "local_section",
        "parent": view.name,
        "origin_3d": list(o),
        "normal_toward_viewer": list(x.cross(y)),
        "screen_right": list(x),
        "screen_up": list(y),
        "offset_mm": list(offset),
        "axis_mm": [list(a), list(b)],
        "scale": scale,
        "material_area_mm2": sum(r.area for r in loops),
        "regions": [r.report() for r in loops],
        "bores": bore_proofs(cut, edges, faces, swap),
        "breaks": breaks,
        "outline": outline,
        "hatches": hatches,
    }


def local_sections(select, shape, faces, sections):
    covered = {b["hole"] for s in sections for b in s["bores"]}
    views = [v for v in select.views.values() if hasattr(v, "geo")]
    size = 4 * max((v.hi - v.lo).magnitude for v in views)
    local = []
    for group in select.hole_groups:
        for row, parent, _, _ in group:
            p = row["parameters"]
            if (
                row["id"] in covered
                or p.get("csink")
                or p.get("spotface")
                or p["bottom"] not in ("through", "flat")
            ):
                continue
            for view in views:
                if view is parent:
                    continue
                candidate = local_cut(shape, faces, select, view, row, size)
                if candidate:
                    local.append(candidate)
                    break
    return local
