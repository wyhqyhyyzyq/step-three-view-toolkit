"""Rank section planes by proven diameter coverage before committing any drawing objects."""

from dataclasses import dataclass
from itertools import combinations

from annotation import TOL
from compact import group_stations
from cut_regions import plane_regions
from ezdxf.math import BoundingBox2d, ConstructionArc, Vec3
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_FORWARD, TopAbs_REVERSED
from recognition import HINT_MM
from shapely.geometry import LineString


def measured_counterbores(records, faces):
    """Resolve two-decimal seat hints only against their named, coaxial inward cylinder faces."""
    for row in records:
        p = row["parameters"]
        seat = p.get("cbore") if row["family"] == "holes" else None
        if seat and seat.get("faces"):
            unit, at = Vec3(p["axis"]), Vec3(p["location"])
            diameters = []
            for index in seat["faces"]:
                if not 0 <= index < len(faces):
                    break
                _, f, surface, _ = faces[index]
                if surface.GetType() != GeomAbs_Cylinder or f.Orientation() != TopAbs_REVERSED:
                    break
                cyl = surface.Cylinder()
                if (
                    unit.cross(cyl.Axis().Direction().Coord()).magnitude > TOL
                    or unit.cross(Vec3(cyl.Location().Coord()) - at).magnitude > TOL
                ):
                    break
                diameters.append(2 * cyl.Radius())
            else:
                delta = abs(diameters[0] - seat["diameter"])
                if TOL < delta <= HINT_MM and max(diameters) - min(diameters) < TOL:
                    actual = {**seat, "diameter": diameters[0], "diameter_hint_mm": seat["diameter"]}
                    row = {**row, "parameters": {**p, "cbore": actual}}
        yield row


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

    def witness(a, b):
        points = [
            BRepBuilderAPI_MakeVertex(gp_Pnt(*(o + x * p.x + y * p.y))).Vertex() for p in (a, a.lerp(b), b)
        ]
        for idx, face in candidates:
            checks = [BRepExtrema_DistShapeShape(pt, face) for pt in points]
            if all(test.IsDone() and test.Value() <= TOL for test in checks):
                return idx
        return None

    hits = []
    for _, a, b in pair:
        index = witness(a, b)
        if index is not None:
            hits.append(index)
            continue
        # A seam between two trimmed half cylinders may cross a straight
        # generator. Require the shared point on both faces, plus each half.
        mid = a.lerp(b)
        halves = [witness(a, mid), witness(mid, b)]
        if None in halves:
            return None
        hits.extend(halves)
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
    part = cb if counter else p
    if not through and ("depth_hint_mm" in part or abs(spans[1] - depth) > HINT_MM):
        return None
    walls = source_walls(faces, pair, o, x, y, center, dia)
    if walls:
        return (
            pair,
            walls[0],
            {
                "cylinder_faces": walls,
                "axial_span_mm": spans[1],
                "depth_hint_mm": part.get("depth_hint_mm", depth),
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
    rear: tuple | None = None
    slots: tuple = ()
    vertical: bool = False

    def bounds(self):
        # The part behind the plane may be wider or taller than the cut face.
        box = BoundingBox2d(p for r in self.regions for p in r)
        for curve in self.rear or ():
            if "points" in curve:
                box.extend(curve["points"])
            elif curve["type"] == "arc":
                box.extend(
                    ConstructionArc(
                        curve["center"], curve["radius"], curve["start_angle"], curve["end_angle"]
                    ).bounding_box
                )
            else:
                c, r = curve["center"], curve["radius"]
                box.extend([(c.x - r, c.y - r), (c.x + r, c.y + r)])
        return box


def cut_lines(loops):
    return [
        ("", *seg[1:])
        for region in loops
        for ring in [region.rim, *region.voids]
        for seg in ring.segments
        if seg[0] == "line"
    ]


def slot_proofs(cut, edges):
    """Only use a true-shape slot whose centre plane opens through the entire section."""
    proofs = []
    for row in cut.slots:
        p = row["parameters"]
        a, b = Vec3(p["end_lo"]), Vec3(p["end_hi"])
        along = (b - a).normalize()
        pos = a.lerp(b) - cut.origin
        if abs(pos.dot(cut.x.cross(cut.y))) > TOL or abs(along.dot(cut.y)) > TOL:
            continue
        center = pos.dot(cut.x)
        width = p["length"] if abs(along.dot(cut.x)) > 1 - TOL else p["width"]
        half = (p["d_hi"] - p["d_lo"]) / 2
        depth = [pos.dot(cut.y) + sign * half for sign in (-1, 1)]
        pair = pair_in_section(edges, 0, center, width, depth)
        if not pair:
            continue
        lo, hi = cut.bounds()
        path = LineString([(center, lo.y), (center, hi.y)])
        if any(region.polygon.intersects(path) for region in cut.regions):
            continue
        proofs.append(
            {
                "slot": row["id"],
                "walls": [e[0] for e in pair],
                "span_mm": width,
                "ends_3d": [list(cut.origin + cut.x * center + cut.y * d) for d in depth],
                "length_direction": list(along),
                "length_mm": p["length"],
                "width_mm": p["width"],
            }
        )
    return proofs


def find_cuts(select, shape, faces, old, size):
    scale = select.views["front"].scale
    options = []
    for parent in select.views.values():
        items = [t for g in select.hole_groups for t in g if t[1] is parent]
        slots = tuple(
            row
            for row, view in select.slots
            if view is parent and all(row["parameters"].get(k) is not None for k in ("d_lo", "d_hi"))
        )
        if not items and not slots:
            continue
        x = Vec3(parent.geo["screen_right"])
        y = Vec3(parent.geo["normal_toward_viewer"])
        stations = group_stations(items, lambda t: t[2].y)
        specs = [(i, d) for i, d in enumerate(old) if any(t[0]["id"] in d["sources"] for t in items)]
        if not specs:
            if not old:
                for row in slots[:6]:
                    p = row["parameters"]
                    o = Vec3(p["end_lo"]).lerp(p["end_hi"])
                    if any(c.parent is parent and abs((o - c.origin).dot(x.cross(y))) < TOL for c in options):
                        continue
                    loops = plane_regions(shape, o, x, y, size)
                    cut = Cut(parent, o, x, y, loops, slots=slots)
                    if loops and slot_proofs(cut, cut_lines(loops)):
                        cut.height = cut.bounds().size.y * scale
                        options.append(cut)
            continue

        seen = set()

        def score(station, specs=specs, seen=seen):
            present = {t[0]["id"] for t in station}
            keys = {i for i, d in specs if present.intersection(d["sources"])}
            return (
                len(keys - seen),
                len(keys),
                any(t[0]["parameters"].get("cbore") for t in station),
                len(present),
            )

        # Give unrepresented sizes first choice before spending the bounded
        # intersection budget on repeated members of the same pattern.
        remaining = list(stations.values())
        for _ in range(min(10, len(remaining))):
            group = max(remaining, key=score)
            remaining.remove(group)
            o = Vec3(group[0][0]["parameters"]["location"])
            loops = plane_regions(shape, o, x, y, size)
            if not loops:
                continue
            pts = [p for r in loops for p in r]
            width, height = [(max(p[j] for p in pts) - min(p[j] for p in pts)) * scale for j in (0, 1)]
            if width > 143 or height > 56:
                continue
            linework = cut_lines(loops)
            proven = set()
            hits = {}
            for i, d in specs:
                for t in group:
                    if t[0]["id"] in d["sources"] and match(linework, faces, t[0], o, x, y, d["expected_mm"]):
                        proven.add(i)
                        hits[t[0]["id"]] = t[0]
            if proven:
                seen.update(proven)
                options.append(
                    Cut(parent, o, x, y, loops, tuple(hits.values()), height, frozenset(proven), slots=slots)
                )
    return options


def best_bundle(options, old, scale, detail=False, covered=frozenset()):
    best = []
    priority = ()
    for n in (1, 2):
        for bundle in combinations(options, n):
            if n == 2:
                # The lower slot may take the taller section. Shared cut arrows need clearance only on the same parent.
                a, b = bundle
                if detail and a.parent is not b.parent:
                    continue
                if not detail and (max(a.height, b.height) > 36.01 or min(a.height, b.height) > 24.01):
                    continue
                if (
                    a.parent is b.parent
                    and abs(a.parent.point(a.origin).y - b.parent.point(b.origin).y) * scale < 17
                ):
                    continue
            keys = set().union(*(c.proven for c in bundle)) - covered
            # One dimension can describe a pattern. A physical plane cannot pass
            # through a second, offset row just because its diameters are equal.
            holes = {f["id"] for c in bundle for f in c.features}
            slots = sum(bool(c.slots) and not c.features for c in bundle)
            total = len(keys)
            if not detail and total < len(old):
                # Two nearby stations may fit only on different sheets. Reserve
                # compatible pairs on the second page before breaking a tie.
                rest = [c for c in options if all(c is not chosen for chosen in bundle)]
                extra = best_bundle(rest, old, scale, detail=True, covered=keys)
                total = len(keys.union(*(c.proven for c in extra)))
            rank = (
                total,
                len(keys),
                sum(len(old[i]["sources"]) for i in keys),
                len(holes),
                slots,
                -n,
                -round(sum(c.height for c in bundle), 4),
            )
            if rank > priority:
                best = sorted(bundle, key=lambda c: (c.height > 24.01, -c.parent.point(c.origin).y))
                priority = rank
    return best
