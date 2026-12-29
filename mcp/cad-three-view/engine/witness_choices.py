"""Verify axial flats and torus sections against their exact source faces."""

from collections import defaultdict

from annotation import TOL
from ezdxf.math import Vec2, Vec3
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Torus


def axial_planes(front, faces):
    direction = Vec3(front.geo["screen_right"])
    levels = []
    for i, _, surf, _ in faces:
        if surf.GetType() != GeomAbs_Plane:
            continue
        plane = surf.Plane()
        if abs(direction.dot(Vec3(plane.Axis().Direction().Coord()))) > 1 - 1e-9:
            levels.append((direction.dot(Vec3(plane.Location().Coord())), i))
    return levels


def section_details(select, section, faces, o, x):
    # A real annular flat may be hidden between two raised rims. Find its wall
    # in the axial section. Do not infer thickness from torus extrema.
    front = select.views["front"]
    origin = x.dot(o)
    planes = select.axial_planes

    def at(z):
        hits = [
            (h, a, b) for h, a, b in section.edges if max(abs(a.x + origin - z), abs(b.x + origin - z)) < TOL
        ]
        return max(hits, key=lambda q: max(q[1].y, q[2].y), default=None)

    def upper(candidate):
        h, a, b = candidate
        return h, "start" if a.y > b.y else "end"

    ends = [
        (z, i)
        for z, i in planes
        if min(abs(z + front.origin.x - front.lo.x), abs(z + front.origin.x - front.hi.x)) < TOL
    ]
    # One terminal flat, one internal seating flat and a raised rim.
    if (
        len(planes) == 2
        and len(ends) == 1
        and not any(d["feature"].startswith("轴肩") or "孔深" in d["feature"] for d in select.items)
    ):
        z1, z2 = [z for z, i in planes]
        one, two = at(z1), at(z2)
        if one and two and abs(z1 - z2) > TOL:
            s1, s2 = [sorted((e[1].y, e[2].y)) for e in (one, two)]
            if min(s1[1], s2[1]) - max(s1[0], s2[0]) > TOL:
                select.linear(
                    section,
                    "平面间壁厚",
                    0,
                    upper(one),
                    upper(two),
                    1,
                    expected=abs(z1 - z2),
                    sources=[f"plane/{i}" for z, i in planes],
                )
    # Verify an analytic arc against the torus section, including the major radius.
    arcs = [
        select.doc.entitydb[h]
        for h in section.evidence["outline"]
        if select.doc.entitydb[h].dxftype() == "ARC"
    ]
    groups = defaultdict(dict)
    for i, _, surf, _ in faces:
        if surf.GetType() != GeomAbs_Torus:
            continue
        torus = surf.Torus()
        axis = Vec3(torus.Axis().Direction().Coord())
        vec = Vec3(torus.Location().Coord()) - o
        if abs(x.dot(axis)) < 1 - 1e-9 or vec.cross(x).magnitude > TOL:
            continue
        for arc in arcs:
            p = Vec2(arc.dxf.center) - section.origin
            if (
                max(
                    abs(p.x - vec.dot(x)),
                    abs(abs(p.y) - torus.MajorRadius()),
                    abs(arc.dxf.radius - torus.MinorRadius()),
                )
                > TOL
            ):
                continue
            key = round(vec.dot(x), 6), round(torus.MajorRadius(), 6)
            groups[round(torus.MinorRadius(), 7)].setdefault(key, (arc, i))
    for radius, group in groups.items():
        arc, i = next(iter(group.values()))
        select.add(
            section,
            "回转圆角 " + str(i),
            "radius",
            {"edge_a": arc.dxf.handle},
            expected=radius,
            count=len(group),
            sources=[f"torus/{idx}" for _, idx in group.values()],
        )
