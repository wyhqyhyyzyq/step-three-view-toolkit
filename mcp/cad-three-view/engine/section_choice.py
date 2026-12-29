"""Rank section planes by proven diameter coverage before committing any drawing objects."""

from dataclasses import dataclass
from itertools import combinations

from annotation import TOL
from cut_regions import plane_regions
from ezdxf.math import Vec3
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_FORWARD, TopAbs_REVERSED


def pair_in_section(edges, j, center, d, along=None):
    # Find an opposing pair of material walls, not merely two points a diameter apart.
    def at(location):
        result = []
        for h, a, b in edges:
            if max(abs(p[j] - location) for p in (a, b)) < TOL:
                result.append((h, a, b))
        return result

    for h, a, b in at(center - d / 2):
        for k, c, e in at(center + d / 2):
            ends = sorted([a[1 - j], b[1 - j]])
            other = sorted([c[1 - j], e[1 - j]])
            if max(abs(u - v) for u, v in zip(ends, other, strict=True)) > TOL:
                continue
            if along is not None and max(abs(u - v) for u, v in zip(ends, sorted(along), strict=True)) > TOL:
                continue
            return (h, a, b), (k, c, e)
    return None


def source_walls(faces, pair, o, x, y, center, dia, *, exterior=False):
    # Compare both real lines to bounded cylinder patches of the correct sense,
    # including both ends. Opposite walls may belong to two half-cylinder faces.
    candidates = []
    orientation = TopAbs_FORWARD if exterior else TopAbs_REVERSED
    for i, f, surf, _ in faces:
        if surf.GetType() != GeomAbs_Cylinder or f.Orientation() != orientation:
            continue
        cyl = surf.Cylinder()
        if abs(2 * cyl.Radius() - dia) > TOL or abs(Vec3(cyl.Axis().Direction().Coord()).dot(y)) < 1 - 1e-9:
            continue
        if (Vec3(cyl.Location().Coord()) - o - x * center).cross(y).magnitude < TOL:
            candidates.append((i, f))
    hits = []
    for _, a, b in pair:
        points = [
            BRepBuilderAPI_MakeVertex(gp_Pnt(*(o + x * p.x + y * p.y))).Vertex() for p in (a, a.lerp(b), b)
        ]
        for idx, face in candidates:
            checks = [BRepExtrema_DistShapeShape(pt, face) for pt in points]
            if all(test.IsDone() and test.Value() <= TOL for test in checks):
                hits.append(idx)
                break
        else:
            return None
    return hits


def match(edges, faces, feature, o, x, y, dia):
    p = feature["parameters"]
    pos = Vec3(p["location"]) - o
    if abs(pos.dot(x.cross(y))) > TOL or abs(abs(Vec3(p["axis"]).dot(y)) - 1) > 1e-9:
        return None
    center, entry = pos.dot(x), pos.dot(y)
    cb = p.get("cbore")
    counter = bool(cb and abs(cb["diameter"] - dia) < TOL)
    direction = 1 if Vec3(p["axis"]).dot(y) > 0 else -1
    start = entry + (cb["depth"] * direction if cb and not counter else 0)
    depth = cb["depth"] if counter else p["depth"]
    pair = pair_in_section(edges, 0, center, dia, [start, start + direction * depth])
    if pair:
        walls = source_walls(faces, pair, o, x, y, center, dia)
        return (pair, walls[0], None) if walls else None
    # Resolve rounded hints against the real walls. A smaller bore must start
    # at the measured counterbore shoulder, never at the rounded depth.
    if cb and not counter:
        shoulder = match(edges, faces, feature, o, x, y, cb["diameter"])
        if not shoulder:
            return None
        start = max((pt.y for pt in shoulder[0][0][1:]), key=lambda y0: direction * y0)
    pair = pair_in_section(edges, 0, center, dia)
    if not pair:
        return None
    spans = sorted(direction * (pt.y - start) for pt in pair[0][1:])
    if abs(spans[0]) > TOL or spans[1] <= TOL:
        return None
    through = not counter and p["bottom"] == "through"
    if not through and abs(spans[1] - depth) > 0.005 + TOL:
        return None
    walls = source_walls(faces, pair, o, x, y, center, dia)
    if walls:
        return (
            pair,
            walls[0],
            {
                "cylinder_faces": walls,
                "axial_span_mm": spans[1],
                "depth_hint_mm": depth,
                "dimensioned_depth": not through,
            },
        )
    return None


@dataclass
class Cut:
    parent: object
    origin: Vec3
    x: Vec3
    y: Vec3
    regions: list
    features: tuple = ()
    height: float = 0.0
    proven: frozenset = frozenset()


def find_cuts(select, shape, faces, old, size, detail=False):
    scale = select.views["front"].scale
    options = []
    for parent in select.views.values():
        items = [t for g in select.hole_groups for t in g if t[1] is parent]
        if not items:
            continue
        x = Vec3(parent.geo["screen_right"])
        y = Vec3(parent.geo["normal_toward_viewer"])
        stations = {}
        for t in items:
            stations.setdefault(round(t[2].y, 6), []).append(t)
        specs = [(i, d) for i, d in enumerate(old) if any(t[0]["id"] in d["sources"] for t in items)]
        if not specs:
            continue

        def score(station, specs=specs):
            present = {t[0]["id"] for t in station}
            keys = [i for i, d in specs if present.intersection(d["sources"])]
            return len(keys), any(t[0]["parameters"].get("cbore") for t in station), len(present)

        # A single sheet has space for at most two cuts. Bound the expensive search.
        for group in sorted(stations.values(), key=score, reverse=True)[:6]:
            o = Vec3(group[0][0]["parameters"]["location"])
            loops = plane_regions(shape, o, x, y, size)
            if not loops:
                continue
            pts = [p for r in loops for p in r]
            width, height = [(max(p[j] for p in pts) - min(p[j] for p in pts)) * scale for j in (0, 1)]
            if width > 143 or height > 56:
                continue
            linework = [
                ("", *seg[1:])
                for r in loops
                for ring in [r.rim, *r.voids]
                for seg in ring.segments
                if seg[0] == "line"
            ]
            proven = set()
            for i, d in specs:
                for t in group:
                    if t[0]["id"] in d["sources"] and match(linework, faces, t[0], o, x, y, d["expected_mm"]):
                        proven.add(i)
                        break
            if proven:
                options.append(
                    Cut(parent, o, x, y, loops, tuple(a[0] for a in group), height, frozenset(proven))
                )
            if len(proven) == len(specs):
                break
    return best_bundle(options, old, scale, detail)


def best_bundle(options, old, scale, detail):
    best = []
    priority = ()
    for n in (1, 2):
        for bundle in combinations(options, n):
            if n == 2:
                # The lower slot may take the taller section. Shared cut arrows need clearance only on the same parent.
                a, b = bundle
                if detail and a.parent is not b.parent:
                    continue
                if max(a.height, b.height) > 36.01 or min(a.height, b.height) > 24.01:
                    continue
                if (
                    a.parent is b.parent
                    and abs(a.parent.point(a.origin).y - b.parent.point(b.origin).y) * scale < 17
                ):
                    continue
            keys = set().union(*(c.proven for c in bundle))
            rank = len(keys), sum(len(old[i]["sources"]) for i in keys), -n, -sum(c.height for c in bundle)
            if rank > priority:
                best = sorted(bundle, key=lambda c: (c.height > 24.01, -c.parent.point(c.origin).y))
                priority = rank
    return best
