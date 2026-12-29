"""Convert exact HLR edges into referenced DXF curves."""

import json
import math
from collections import defaultdict
from itertools import pairwise

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepLib import BRepLib
from OCP.GeomAbs import (
    GeomAbs_BSplineCurve,
    GeomAbs_Circle,
    GeomAbs_Ellipse,
    GeomAbs_Line,
)
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def shapes(s, k):
    e = TopExp_Explorer(s, k)
    res = []
    while e.More():
        res.append(e.Current())
        e.Next()
    return res


def xy(p):
    return [p.X(), p.Y()]


def flat_error(p, a, b):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    den = dx * dx + dy * dy
    if den < 1e-24:
        return math.dist(p, a)
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / den))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def straight_projection(c, a, b):
    if c.GetType() != GeomAbs_BSplineCurve or c.Degree() != 1 or c.IsPeriodic():
        return False
    # HLR can encode a straight edge as a degree-one polyline. Verify *all*
    # poles on one line, monotonically ordered, before allowing a LINE witness.
    length = math.dist(a, b)
    if length < 1e-7:
        return False
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    prev = -math.inf
    spline = c.BSpline()
    for i in range(1, spline.NbPoles() + 1):
        x, y = xy(spline.Pole(i))
        t = (x - a[0]) * ux + (y - a[1]) * uy
        if abs((x - a[0]) * uy - (y - a[1]) * ux) > 1e-7 or t < prev - 1e-7:
            return False
        prev = t
    return True


def edge_item(e):
    c = BRepAdaptor_Curve(TopoDS.Edge(e))
    u0 = c.FirstParameter()
    u1 = c.LastParameter()
    a = xy(c.Value(u0))
    b = xy(c.Value(u1))
    kind = c.GetType()
    if kind == GeomAbs_Line or straight_projection(c, a, b):
        if math.dist(a, b) < 1e-7:
            return None
        return {"type": "line", "points": [a, b]}
    if kind == GeomAbs_Circle:
        circ = c.Circle()
        center = xy(circ.Location())
        radius = circ.Radius()
        if abs(abs(u1 - u0) - 2 * math.pi) < 1e-6:
            return {"type": "circle", "center": center, "radius": radius}
        start = math.degrees(math.atan2(a[1] - center[1], a[0] - center[0])) % 360
        end = math.degrees(math.atan2(b[1] - center[1], b[0] - center[0])) % 360
        ccw = circ.Axis().Direction().Z() > 0
        return {
            "type": "arc",
            "center": center,
            "radius": radius,
            "start_angle": start if ccw else end,
            "end_angle": end if ccw else start,
        }
    samples = [(u0, a)]

    def split(ua, ub, pa, pb, depth=0):
        um = (ua + ub) / 2
        pm = xy(c.Value(um))
        q1 = xy(c.Value((3 * ua + ub) / 4))
        q3 = xy(c.Value((ua + 3 * ub) / 4))
        if (
            depth < 18
            and max(flat_error(pm, pa, pb), flat_error(q1, pa, pb), flat_error(q3, pa, pb)) > 0.0015
        ):
            split(ua, um, pa, pm, depth + 1)
            split(um, ub, pm, pb, depth + 1)
        else:
            samples.append((ub, pb))

    knots = [u0 + (u1 - u0) * j / 8 for j in range(9)]
    if kind == GeomAbs_Ellipse:
        # Keep the actual stationary points in the editable polyline. For a
        # rotated ellipse they normally lie between the tessellation knots.
        ellipse = c.Ellipse()
        x = ellipse.XAxis().Direction().Coord()
        y = ellipse.YAxis().Direction().Coord()
        for j in (0, 1):
            t = math.atan2(ellipse.MinorRadius() * y[j], ellipse.MajorRadius() * x[j])
            t = u0 + (t - u0) % math.pi
            for value in (t, t + math.pi):
                if u0 < value < u1 and all(abs(value - u) > 1e-12 for u in knots):
                    knots.append(value)
        knots.sort()
    for ua, ub in pairwise(knots):
        split(ua, ub, xy(c.Value(ua)), xy(c.Value(ub)))
    # Chord-error control alone can miss an extremum between samples. Refine
    # the four support brackets on the actual curve and keep their parameters
    # in order. No bounding-box corner is inserted as a dimension witness.
    extra = {}
    for j in (0, 1):
        for sign in (-1, 1):
            i = max(range(len(samples)), key=lambda k: sign * samples[k][1][j])
            left = samples[max(i - 1, 0)][0]
            right = samples[min(i + 1, len(samples) - 1)][0]
            for _ in range(36):
                u, v = (2 * left + right) / 3, (left + 2 * right) / 3
                if sign * (xy(c.Value(u))[j] - xy(c.Value(v))[j]) > 0:
                    right = v
                else:
                    left = u
            u = (left + right) / 2
            p = xy(c.Value(u))
            if sign * (p[j] - samples[i][1][j]) > 1e-9:
                extra[u] = p
    return {"type": "polyline", "points": [p for _, p in sorted(samples + list(extra.items()))]}


def collect(comps):
    arr = []
    seen = set()
    for comp in comps:
        if comp.IsNull():
            continue
        BRepLib.BuildCurves3d_s(comp)
        for e in shapes(comp, TopAbs_EDGE):
            it = edge_item(e)
            if it is None:
                continue
            key = json.dumps(it, sort_keys=True, default=float)
            if key in seen:
                continue
            seen.add(key)
            arr.append(it)
    return arr


def join_visible(visible):
    """Rebuild a circle only from complementary, fully visible arcs."""
    groups = defaultdict(list)
    replace, omit = {}, set()
    for idx, curve in enumerate(visible):
        if curve["type"] == "arc":
            key = tuple(round(float(x), 7) for x in (*curve["center"], curve["radius"]))
            groups[key].append(idx)
    for indices in groups.values():
        if len(indices) < 2:
            continue
        arcs = [visible[i] for i in indices]
        first = arcs[0]
        radius = first["radius"]
        if radius <= 1e-6 or any(
            math.dist(first["center"], a["center"]) + abs(radius - a["radius"]) > 1e-7 for a in arcs
        ):
            continue
        # Move the seam to a real start point. Equal sums alone can hide a gap and an overlap.
        origin = first["start_angle"]
        spans = sorted(
            ((a["start_angle"] - origin) % 360.0, (a["end_angle"] - a["start_angle"]) % 360.0) for a in arcs
        )
        eps = min(1e-7, math.degrees(1e-7 / radius))
        cursor = 0.0
        for start, length in spans:
            if abs(start - cursor) > eps or length <= eps:
                break
            cursor = start + length
        else:
            if abs(cursor - 360.0) <= eps:
                replace[indices[0]] = {
                    "type": "circle",
                    "center": first["center"],
                    "radius": radius,
                    "source_visible_arcs": arcs,
                }
                omit.update(indices[1:])
    return [replace.get(i, v) for i, v in enumerate(visible) if i not in omit]
