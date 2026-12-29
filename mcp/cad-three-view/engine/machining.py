"""Feature dimensions proved by the solid and by visible projection or section lines."""

import math
from collections import defaultdict
from dataclasses import dataclass

from annotation import TOL, on_arc, same_boss_profile
from ezdxf.math import Vec2, Vec3
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_EDGE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from project_step import shapes
from recognition import HINT_MM, canonical, cylinder_ends, full_cylinder_area, planar_faces
from section_choice import pair_in_section


def lines(view, center):
    return [
        (e.dxf.handle, Vec2(e.dxf.start) - center, Vec2(e.dxf.end) - center)
        for e in view.edges
        if e.dxftype() == "LINE"
    ]


def diameter(select, view, pair, value, label, side, sources, j=1, **proof):
    def anchor(wall):
        h, p, q = wall
        return h, "start" if side * (p[1 - j] - q[1 - j]) > 0 else "end"

    if not pair:
        select.gaps.append(label + " 未核实两侧真径")
        return None
    return select.linear(
        view,
        label,
        j,
        anchor(pair[0]),
        anchor(pair[1]),
        side,
        expected=value,
        sources=sources,
        true_diameter=True,
        **proof,
    )


@dataclass
class Band:
    start: Vec3
    end: Vec3
    diameter: float
    faces: list

    def side_views(self, views):
        """A round end alone cannot establish the axial extent of a boss."""
        for view in views.values():
            p, q = view.point(self.start), view.point(self.end)
            j = int(abs(p.x - q.x) > abs(p.y - q.y))
            if abs(p[j] - q[j]) > TOL or abs(p.distance(q) - self.start.distance(self.end)) > TOL:
                continue
            pair = pair_in_section(lines(view, p), j, 0, self.diameter, (0, (q - p)[1 - j]))
            if pair:
                yield view, j, pair

    def end_view(self, views):
        for view in views.values():
            p = view.point(self.start)
            if p.distance(view.point(self.end)) < TOL and view.circle(p, self.diameter) is not None:
                return view
        return None


def cylinders(faces, *, inward=False):
    # STEP exporters often split one cylinder into two half-cylinders. Exclude
    # trimmed faces, local arcs and modelled threads by checking the full area.
    groups = defaultdict(list)
    for i, face, surf, area in faces:
        if surf.GetType() != GeomAbs_Cylinder or (face.Orientation() == TopAbs_REVERSED) != inward:
            continue
        cyl = surf.Cylinder()
        a, b = sorted(
            cylinder_ends(surf),
            key=lambda p: tuple(round(v, 6) for v in p),
        )
        d = 2 * cyl.Radius()
        groups[tuple(round(v, 6) for v in (*a, *b, d))].append((i, area, a, b, d))
    for members in groups.values():
        _, _, a, b, d = members[0]
        area = sum(m[1] for m in members)
        if full_cylinder_area(area, d, a.distance(b)):
            yield Band(a, b, d, [m[0] for m in members])


def full_outline(view, band):
    """Demand a real outer circle enclosing the entire end view, including diagonals."""
    p = view.point(band.start)
    r = band.diameter / 2
    if (
        view.lo.distance(p - Vec2(r, r)) > TOL
        or view.hi.distance(p + Vec2(r, r)) > TOL
        or any(q.distance(p) > r + TOL for q, _, _ in view.points)
    ):
        return False
    for e in view.edges:
        if e.dxftype() == "LWPOLYLINE" and any(Vec2(a).distance(p) > r + TOL for a in e.vertices_in_wcs()):
            return False
        if e.dxftype() in ("ARC", "CIRCLE"):
            v = Vec2(e.dxf.center) - p
            if v.magnitude + e.dxf.radius > r + TOL and on_arc(e, v.angle_deg):
                return False
    return True


def outer_diameter(select, bands):
    """Replace two rectangular extents only for a proven complete round envelope."""
    for band in sorted(bands, key=lambda b: -b.diameter):
        end = band.end_view(select.views)
        if not end or not full_outline(end, band):
            continue
        for view, j, pair in band.side_views(select.views):
            if not diameter(
                select,
                view,
                pair,
                band.diameter,
                "外圆直径",
                1,
                [f"cylinder/{n}" for n in band.faces],
                j,
                cylinder_face=band.faces[0],
                outer_lane=True,
            ):
                continue
            center = end.point(band.start)
            # A coaxial bore needs an axis, not two dimensions equal to the radius.
            select.located[end.name] = [
                row for row in select.located[end.name] if row[0].distance(center) > TOL
            ]
            model = select.doc.modelspace()
            for v in (Vec2(1, 0), Vec2(0, 1)):
                span = v * (band.diameter / 2 + 2 / end.scale)
                model.add_line(
                    center - span, center + span, dxfattribs={"layer": "CENTER", "ltscale": 1 / end.scale}
                )
            return {"front": "XY", "top": "XZ", "left": "YZ"}[end.name]
    return ""


def measured_boss(row, bands):
    """A named cylindrical face can belong to just one complete band."""
    params = row["parameters"]
    axis = Vec3(params["axis"])
    if abs(axis.magnitude - 1) > TOL:
        return None
    for band in bands:
        base, tip = sorted((band.start, band.end), key=axis.dot)
        height = base.distance(tip)
        if (
            not row["faces"] or not set(row["faces"]).issubset(band.faces)
            or abs(band.diameter - params["diameter"]) > 0.00005 + TOL
            or abs(height - params["height"]) > HINT_MM
            or tip.distance(params["location"]) > HINT_MM
            or (tip - base).normalize().cross(axis).magnitude > TOL
        ):
            continue
        return band, tip, height
    return None


def boss_ends(band, base, tip, faces):
    """Trace both full rims to adjacent STEP faces, including split cylinders."""
    axis = (tip - base).normalize()
    turns = [0.0, 0.0]
    ends = [{}, {}]
    for index in band.faces:
        for edge in shapes(faces[index][1], TopAbs_EDGE):
            curve = BRepAdaptor_Curve(TopoDS.Edge(edge))
            if curve.GetType() != GeomAbs_Circle:
                continue
            circle = curve.Circle()
            center = Vec3(circle.Location().Coord())
            k = int(center.distance(tip) <= TOL)
            if (
                center.distance((base, tip)[k]) > TOL
                or abs(2 * circle.Radius() - band.diameter) > TOL
                or axis.cross(circle.Axis().Direction().Coord()).magnitude > TOL
            ):
                return None
            neighbors = [
                (i, surface) for i, face, surface, _ in faces if i not in band.faces
                and any(edge.IsSame(e) for e in shapes(face, TopAbs_EDGE))
            ]
            if len(neighbors) != 1:
                return None
            i, surface = neighbors[0]
            if surface.GetType() == GeomAbs_Plane:
                if axis.cross(surface.Plane().Axis().Direction().Coord()).magnitude > TOL:
                    return None
            ends[k][i] = surface.GetType().name.removeprefix("GeomAbs_")
            turns[k] += curve.LastParameter() - curve.FirstParameter()
    if any(abs(angle - math.tau) * band.diameter / 2 > TOL for angle in turns):
        return None
    return [[{"face": i, "type": kind} for i, kind in sorted(end.items())] for end in ends]


def boss(select, row, bands, faces):
    measured = measured_boss(row, bands)
    if not measured:
        return False
    name = row["id"]
    band, tip, height = measured
    end = band.end_view(select.views)
    if not end or full_outline(end, band):
        return False
    base = band.start if tip == band.end else band.end
    rims = boss_ends(band, base, tip, faces)
    if not rims:
        return False
    center = end.point(tip)
    circles = [
        c for c in end.circles
        if Vec2(c.dxf.center).distance(center) <= TOL and abs(2 * c.dxf.radius - band.diameter) <= TOL
    ]
    if len(circles) != 1:
        return False
    handle = circles[0].dxf.handle
    location = next(
        ((key[0], fid) for pt, key, fid in select.located[end.name]
         if key[1] == "center" and pt.distance(center) <= TOL), None
    )
    witness = dict(
        feature=name, cylinder_faces=band.faces, end_faces=rims,
        base_3d=list(base), tip_3d=list(tip), axis=list((tip - base).normalize()),
        diameter_mm=band.diameter, height_mm=height, area_mm2=sum(faces[i][3] for i in band.faces),
        end_view=end.name, end_circle=handle, center_mm=list(center),
        location_circle=location[0] if location else handle,
        location_source=location[1] if location else name,
    )
    planar = all(e["type"] == "Plane" for rim in rims for e in rim)
    for view, j, pair in band.side_views(select.views):
        key = view.name, pair[0][0], pair[1][0]
        previous = select.boss_profiles.get(key)
        if previous:
            if not all(same_boss_profile(w, witness) for w in previous[0]["boss_witnesses"]):
                continue
            for item in previous:
                item["sources"].append(name)
                item["count"] = len(item["sources"])
                item["boss_witnesses"].append(witness)
            break
        width = diameter(
            select,
            view,
            pair,
            band.diameter,
            name + " 凸台直径",
            1,
            [name],
            j,
            cylinder_face=band.faces[0],
            boss_witnesses=[witness],
        )
        if not width:
            return False
        h = pair[0][0]
        length = select.linear(
            view,
            name + (" 凸台高度" if planar else " 凸台柱段长度"),
            1 - j,
            (h, "start"),
            (h, "end"),
            -1,
            expected=height,
            sources=[name],
            cylinder_face=band.faces[0],
            boss_witnesses=[witness],
        )
        if not length:
            select.items.remove(width)
            return False
        select.boss_profiles[key] = (width, length)
        break
    else:
        return False
    if not location:
        select.locate(end, center, (handle, "center"), name)
    if not planar:
        select.gaps.append(name + " 柱段端部存在过渡面，仅核直段长度，凸台总高需复核")
    return True


def measured_slot(row, faces):
    """Recover both end centres, radius and axial limits before looking at DXF arcs."""
    p = row["parameters"]
    if not p.get("end_radius") or not p.get("end_lo") or not p.get("end_hi"):
        return None
    ends = []
    for index in row["faces"]:
        if not 0 <= index < len(faces):
            return None
        _, face, surface, _ = faces[index]
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        angle = surface.LastUParameter() - surface.FirstUParameter()
        if face.Orientation() != TopAbs_REVERSED or abs(angle - math.pi) > TOL:
            return None
        a, b = cylinder_ends(surface)
        if a.distance(b) <= TOL:
            return None
        ends.append((a.lerp(b), surface.Cylinder().Radius(), a, b))
    if len(ends) != 2:
        return None
    (a, r, u, v), (b, other, s, t) = sorted(ends, key=lambda e: e[0].distance(p["end_lo"]))
    span = b - a
    if span.magnitude <= TOL or abs(r - other) > TOL:
        return None
    if min(max((u + span).distance(i), (v + span).distance(j)) for i, j in ((s, t), (t, s))) > TOL:
        return None
    axis = canonical(v - u)
    if abs(span.dot(axis)) > TOL:
        return None
    lo, hi = a - span.normalize(r), b + span.normalize(r)
    origin = Vec3(p.get("origin", (0, 0, 0)))
    if p.get("depth_axis") and axis.dot(p["depth_axis"]) < 0:
        axis = -axis
    d_lo, d_hi = sorted((pt - origin).dot(axis) for pt in (u, v))
    exact = dict(length=lo.distance(hi), width=2 * r, end_radius=r, d_lo=d_lo, d_hi=d_hi)
    if any(p.get(key) is None or abs(p[key] - value) > HINT_MM for key, value in exact.items()):
        return None
    if lo.distance(p["end_lo"]) > HINT_MM or hi.distance(p["end_hi"]) > HINT_MM:
        return None
    return {**row, "parameters": {**p, **exact, "end_lo": list(lo), "end_hi": list(hi)}}


def visible_span(edges, a, b):
    """Contiguous collinear pieces may be split by a projected corner or seam."""
    j = int(abs(a.y - b.y) > abs(a.x - b.x))
    if abs(a[1 - j] - b[1 - j]) > TOL or abs(a[j] - b[j]) <= TOL:
        return None
    lo, hi = sorted([a[j], b[j]])
    pieces = []
    for h, p, q in edges:
        if max(abs(p[1 - j] - a[1 - j]), abs(q[1 - j] - a[1 - j])) > TOL or abs(p[j] - q[j]) <= TOL:
            continue
        left, right = sorted([(p[j], "start"), (q[j], "end")])
        if left[0] >= lo - TOL and right[0] <= hi + TOL:
            pieces.append((left[0], right[0], (h, left[1]), (h, right[1])))
    end, anchor = lo, None
    for x, y, k1, k2 in sorted(pieces):
        if x > end + TOL:
            break
        if end < y:
            anchor = anchor or k1
            end = y
            if abs(end - hi) < TOL:
                return j, anchor, k2
    return None


def through_step(select, row, faces):
    p, name = row["parameters"], row["id"]
    section = p["section"]
    if len(section) != 3 or p["axis"] not in ("x", "y", "z"):
        return False
    k = "xyz".index(p["axis"])
    planes = planar_faces(row, faces)
    if not planes or any(abs(normal[k]) > TOL for normal, _ in planes):
        return False
    vertices = [(i, v) for i, (_, corners) in enumerate(planes) for v in corners]
    lo, hi = min(v[k] for _, v in vertices), max(v[k] for _, v in vertices)
    limit = 0.0005 + TOL  # three decimals in the recognizer's section
    if abs(hi - lo - p["length"]) > limit:
        return False
    ij = [j for j in range(3) if j != k]
    points, supports = [], []
    for pair in section:
        hits = [(i, v) for i, v in vertices if all(abs(v[j] - a) <= limit for j, a in zip(ij, pair, strict=True))]
        if not hits or any(abs(v[j] - hits[0][1][j]) > TOL for _, v in hits for j in ij):
            return False
        supports.append({i for i, _ in hits})
        coords = list(hits[0][1])
        coords[k] = (lo + hi) / 2
        points.append(Vec3(coords))
    # Each leg must be supported by one of the actual named faces at both ends.
    if not (supports[0] & supports[1] and supports[1] & supports[2]):
        return False
    center = points[0].lerp(points[2])
    if any(abs(center[j] - p["at"][j]) > limit for j in range(3)):
        return False
    for view in select.views.values():
        if abs(view.geo["normal_toward_viewer"][k]) < 1 - 1e-9:
            continue
        a, b, c = map(view.point, points)
        edges = lines(view, Vec2())
        legs = [visible_span(edges, a, b), visible_span(edges, b, c)]
        if not all(legs) or legs[0][0] == legs[1][0]:
            continue
        for (j, start, end), outer in zip(legs, (a, c), strict=True):
            side = 1 if outer[1 - j] > view.lo.lerp(view.hi)[1 - j] else -1
            select.linear(
                view,
                name + " 台阶" + "XY"[j],
                j,
                start,
                end,
                side,
                sources=[name],
                expected=outer.distance(b),
                step_faces=row["faces"],
            )
        return True
    return False


def bolt_circle(select, group, bands, bore):
    """Substitute polar positioning only with a verified datum and a complete regular orbit."""
    if len(group) < 3 or not bore:
        return False
    row, view, _, _ = group[0]
    p = row["parameters"]
    normal = Vec3(p["axis"])
    for r, v, _, _ in group:
        other = r["parameters"]
        if (
            v is not view
            or normal.distance(other["axis"]) > TOL
            or abs(normal.dot(Vec3(p["location"]) - Vec3(other["location"]))) > TOL
        ):
            return False
    pts = [Vec2(edge.dxf.center) for _, _, _, edge in group]
    center = sum(pts, Vec2()) / len(pts)
    datum = next(
        (b for b in bands if view.point(b.start).distance(center) < TOL and b.end_view(select.views) is view),
        None,
    )
    if not datum:
        return False
    marked = mark_orbit(
        select, view, [e for *_, e in group], view.circle(center, datum.diameter), bore["sources"]
    )
    if marked:
        bore["equally_spaced"] = True
    return marked


def mark_orbit(select, view, circles, datum, sources):
    """Use a real concentric outline for the origin, never an inferred pitch circle."""
    if datum is None:
        return False
    center = Vec2(datum.dxf.center)
    pts = [Vec2(edge.dxf.center) for edge in circles]
    if len(pts) < 3 or any(abs(c.dxf.radius - circles[0].dxf.radius) > TOL for c in circles):
        return False
    vectors = [pt - center for pt in pts]
    radius = vectors[0].magnitude
    step = math.tau / len(vectors)
    angles = sorted(v.angle % math.tau for v in vectors)
    if (
        radius < TOL
        or any(abs(v.magnitude - radius) > TOL for v in vectors)
        or any(abs(a - angles[0] - i * step) * radius > TOL for i, a in enumerate(angles))
    ):
        return False
    first = min(range(len(vectors)), key=lambda i: abs(vectors[i].angle))
    ray = vectors[first]
    if abs(ray.y) > TOL and abs(ray.angle_deg) < 0.01:
        return False
    model = select.doc.modelspace()
    attrs = {"layer": "CENTER", "ltscale": 1 / view.scale}
    # Fit a whole number of CENTER cycles per hole interval. Prefer a
    # long dash through every centre, not a gap on every other hole.
    arc = radius * step
    nominal = arc * view.scale / 15

    def error(repeats):
        phase = (repeats * ray.angle / step) % 1
        return (not 0.06 <= phase <= 0.60, abs(nominal - repeats))

    times = min(range(max(1, round(nominal) - 2), round(nominal) + 4), key=error)
    guide = model.add_circle(center, radius, dxfattribs={**attrs, "ltscale": arc / (15 * times)})
    evidence = {
        "circle": guide.dxf.handle,
        "members": [e.dxf.handle for e in circles],
        "datum": datum.dxf.handle,
        "first": first,
    }
    name = sources[0]
    select.add(
        view,
        name + " 孔组分布圆",
        "diameter",
        {"edge_a": guide.dxf.handle},
        expected=radius * 2,
        sources=sources,
        bolt_circle=evidence,
    )
    if abs(ray.y) > TOL:
        ref = model.add_line(center, center + Vec2(radius, 0), dxfattribs=attrs)
        radial = model.add_line(center, pts[first], dxfattribs=attrs)
        select.add(
            view,
            name + " 孔组起始角",
            "angular",
            {"edge_a": ref.dxf.handle, "edge_b": radial.dxf.handle},
            expected=abs(ray.angle_deg),
            sources=sources,
            bolt_circle=evidence,
        )
    for i, (pt, vec) in enumerate(zip(pts, vectors, strict=True)):
        delta = vec.normalize(circles[i].dxf.radius + 1.8 / view.scale)
        start = pt if i == first and abs(ray.y) > TOL else pt - delta
        model.add_line(start, pt + delta, dxfattribs=attrs)
    return True


def seat_level(row, seats):
    """Validate both the shoulder station and the planar extents of a level."""
    p = row["parameters"]
    labels = [p.get(k) for k in ("height_axis", "x_axis", "y_axis")]
    if not all(label in ("x", "y", "z") for label in labels):
        return False
    h, x, y = ("xyz".index(a) for a in labels)
    pos = p["origin"]
    matching = [
        (pt, r) for pt, r, axis in seats if abs(axis[h]) > 1 - 1e-9 and abs(pt[h] - pos[h] - p["z"]) <= TOL
    ]
    if not matching or len(matching) != len(row.get("faces", [])):
        return False
    for j, key in ((x, "x_span"), (y, "y_span")):
        ends = [pt[j] + s * r - pos[j] for pt, r in matching for s in (-1, 1)]
        if max(abs(u - v) for u, v in zip((min(ends), max(ends)), p[key], strict=True)) > TOL:
            return False
    return True


def unresolved_levels(records, items, axial):
    """Do not hide a riser merely because another feature has the same height."""
    shown = {source for d in items for source in d["sources"]}
    shoulders = {
        source
        for d in items
        if d.get("counterbore") or d["feature"].endswith(" 沉孔深")
        for source in d["sources"]
    }
    covered, seats = set(), []
    for row in records:
        name, family, p = row["id"], row["family"], row["parameters"]
        if family == "holes" and name in shoulders and p.get("cbore"):
            axis, cb = Vec3(p["axis"]), p["cbore"]
            seats.append((Vec3(p["location"]) + axis * cb["depth"], cb["diameter"] / 2, axis))
        if (name in shown and family in {"slots", "chamfers", "through_steps", "pockets", "bosses"}) or (
            family == "turned_bodies" and axial and any(i["feature"].startswith("轴肩 ") for i in items)
        ):
            covered.update(row.get("constituent_faces", row["faces"]))
    for row in records:
        if row["family"] not in ("step_levels", "risers"):
            continue
        if row.get("faces") and set(row["faces"]) <= covered:
            continue
        if row["family"] == "step_levels" and seat_level(row, seats):
            continue
        yield row["id"] + " 台阶面未由已标特征完整解释，需核位置与高度"
