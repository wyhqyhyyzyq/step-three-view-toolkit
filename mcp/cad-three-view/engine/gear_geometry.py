"""Conventional spur-gear envelopes derived from one pair of periodic end wires."""

import math
from collections import defaultdict
from dataclasses import dataclass

from ezdxf.math import Vec3
from machining import cylinders
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeSolid,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.Extrema import Extrema_ExtPC
from OCP.GeomAbs import (
    GeomAbs_Circle,
    GeomAbs_Cylinder,
    GeomAbs_Line,
    GeomAbs_Plane,
    GeomAbs_SurfaceOfExtrusion,
)
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.ShapeFix import ShapeFix_Face
from OCP.TopAbs import TopAbs_EDGE, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_WIRE
from OCP.TopoDS import TopoDS
from project_step import shapes, view_directions
from recognition import canonical, face_info

EPS = 1e-6


@dataclass
class Rim:
    index: int
    wire: object
    internal: bool
    center: Vec3
    tip: float
    root: float
    variation: float
    count: int


def periodic(arcs, center, axis):
    """Equal radii alone do not prove equal pitch or a complete set of teeth."""
    base = arcs[0][0] - center
    side = axis.cross(base)
    angles = []
    for pt, span in arcs:
        ray = pt - center
        if abs(span - arcs[0][1]) * base.magnitude > EPS or span >= math.tau / len(arcs):
            return False
        angles.append(math.atan2(side.dot(ray), base.dot(ray)) % math.tau)
    angles.sort()
    return all(
        abs(a - angles[0] - i * math.tau / len(arcs)) * base.magnitude < EPS for i, a in enumerate(angles)
    )


def radial_range(curve, center):
    # Some exporters trim the tip arcs slightly off-axis. The arc's own radius
    # is then NOT the radius swept about the gear axis. Include both endpoints.
    if Vec3(curve.Circle().Location().Coord()).distance(center) < EPS:
        return [curve.Circle().Radius()] * 2
    p = gp_Pnt(*center)
    values = [p.Distance(curve.Value(t)) for t in (curve.FirstParameter(), curve.LastParameter())]
    ex = Extrema_ExtPC(p, curve)
    if ex.IsDone():
        values.extend(math.sqrt(ex.SquareDistance(i)) for i in range(1, ex.NbExt() + 1))
    return min(values), max(values)


def rim_candidates(faces):
    for i, face, surf, _ in faces:
        if surf.GetType() != GeomAbs_Plane:
            continue
        normal = Vec3(surf.Plane().Axis().Direction().Coord())
        for raw in shapes(face, TopAbs_WIRE):
            edges = shapes(raw, TopAbs_EDGE)
            if len(edges) < 24:
                continue
            groups = defaultdict(list)
            for edge in edges:
                curve = BRepAdaptor_Curve(TopoDS.Edge(edge))
                if curve.GetType() != GeomAbs_Circle:
                    continue
                circle = curve.Circle()
                lo, hi = curve.FirstParameter(), curve.LastParameter()
                key = round(circle.Radius(), 5), round(hi - lo, 6)
                groups[key].append((Vec3(curve.Value((lo + hi) / 2).Coord()), hi - lo, curve))
            lands = []
            for group in groups.values():
                if len(group) < 6:
                    continue
                center = sum((p for p, _, _ in group), Vec3()) / len(group)
                if any(
                    Vec3(c.Circle().Location().Coord()).distance(center) > 0.01 * c.Circle().Radius()
                    for _, _, c in group
                ):
                    continue
                if periodic([(p, span) for p, span, _ in group], center, normal):
                    spans = [radial_range(c, center) for _, _, c in group]
                    lo, hi = min(s[0] for s in spans), max(s[1] for s in spans)
                    if max(max(s[0] - lo, hi - s[1]) for s in spans) < EPS:
                        lands.append((lo, hi, center, len(group)))
            if len(lands) != 2:
                continue
            internal = not raw.IsSame(BRepTools.OuterWire_s(face))
            (low, lo_hi, center, n), (hi_lo, high, other, count) = sorted(lands, key=lambda a: a[0])
            if n == count and center.distance(other) < EPS and hi_lo - lo_hi > EPS:
                tip, root = (low, high) if internal else (high, low)
                yield Rim(i, TopoDS.Wire(raw), internal, center, tip, root, max(lo_hi - low, high - hi_lo), n)


def repeating_profile(rim, axis):
    """Check the flanks too. A single damaged tooth can retain both circular lands."""
    walk = BRepTools_WireExplorer(rim.wire)
    samples = []
    while walk.More():
        edge = walk.Current()
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        if edge.Orientation() == TopAbs_REVERSED:
            a, b = b, a
        samples.extend(Vec3(curve.Value(a + (b - a) * t).Coord()) - rim.center for t in (0, 0.25, 0.5, 0.75))
        walk.Next()
    step, rem = divmod(len(samples), rim.count)
    if rem or step < 16 or step % 4 or len(samples) != 4 * len(shapes(rim.wire, TopAbs_EDGE)):
        return False
    angle = math.copysign(math.tau / rim.count, samples[0].cross(samples[step]).dot(axis))
    c, s = math.cos(angle), math.sin(angle)
    low, high = sorted((rim.root, rim.tip))
    return all(
        low - EPS <= p.magnitude <= high + EPS
        and (p * c + axis.cross(p) * s).distance(samples[(i + step) % len(samples)]) < EPS
        for i, p in enumerate(samples)
    )


def flank_faces(faces, first, last, axis, width):
    """Each flank must connect both rims by two complete, straight generators."""
    ends = [{hash(e): e for e in shapes(r.wire, TopAbs_EDGE)} for r in (first, last)]
    index = ends[0] | ends[1]
    if len(index) != sum(len(shapes(r.wire, TopAbs_EDGE)) for r in (first, last)):
        return None
    band = set()
    for i, face, surf, _ in faces:
        if i in (first.index, last.index):
            continue
        edges = shapes(face, TopAbs_EDGE)
        ids = {hash(e) for e in edges if hash(e) in index and index[hash(e)].IsSame(e)}
        if not ids:
            continue
        if len(edges) != 4 or any(len(ids & end.keys()) != 1 for end in ends):
            return None
        # Reject helical or crowned teeth, even if both end profiles look alike.
        if surf.GetType() == GeomAbs_SurfaceOfExtrusion:
            if Vec3(surf.Direction().Coord()).cross(axis).magnitude > EPS:
                return None
        elif surf.GetType() not in (GeomAbs_Cylinder, GeomAbs_Plane):
            return None
        for edge in edges:
            if hash(edge) in ids:
                continue
            c = BRepAdaptor_Curve(TopoDS.Edge(edge))
            if (
                c.GetType() != GeomAbs_Line
                or abs(c.LastParameter() - c.FirstParameter() - width) > EPS
                or Vec3(c.Line().Direction().Coord()).cross(axis).magnitude > EPS
            ):
                return None
        band.add(i)
    return band if len(band) == len(ends[0]) == len(ends[1]) else None


def envelope(faces, rims, band, axis, width, radius):
    """Replace only the tooth wire and its flanks. Retain bore, hub, key and web topology."""
    base = rims[0].center
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*base), gp_Dir(*axis)), radius, width).Shape()
    sew = BRepBuilderAPI_Sewing(EPS)
    caps = {}
    for _, f, s, _ in face_info(cyl):
        if s.GetType() == GeomAbs_Cylinder:
            sew.Add(f)
        else:
            end = int((Vec3(s.Plane().Location().Coord()) - base).dot(axis) > width / 2)
            caps[rims[end].index] = (rims[end], BRepTools.OuterWire_s(f))
    for i, face, surf, _ in faces:
        if i in band:
            continue
        if i in caps:
            rim, circle = caps[i]
            outer = BRepTools.OuterWire_s(face)
            made = BRepBuilderAPI_MakeFace(surf.Plane(), outer if rim.internal else circle, True)
            for w in shapes(face, TopAbs_WIRE):
                if not w.IsSame(outer):
                    made.Add(circle if w.IsSame(rim.wire) else TopoDS.Wire(w))
            fix = ShapeFix_Face(made.Face())
            fix.FixOrientation()
            face = fix.Face()
        sew.Add(face)
    sew.Perform()
    shell = sew.SewedShape()
    if shell.IsNull() or shell.ShapeType() != TopAbs_SHELL or sew.NbFreeEdges():
        raise ValueError("替换齿圈后未得到单个闭合壳。")
    body = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shell)).Solid()
    if not BRepLib.OrientClosedSolid_s(body) or not BRepCheck_Analyzer(body).IsValid():
        raise ValueError("齿圈表示体无效。")
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(body, props, 1e-10, True, False)
    return body, props.Mass()


def mounting_bores(faces, a, b, axis):
    """Require complete inner cylinders joining the very same two end faces."""
    ends = [{hash(edge) for edge in shapes(faces[r.index][1], TopAbs_EDGE)} for r in (a, b)]
    for band in cylinders(faces, inward=True):
        relative = band.start - a.center
        if (
            relative.cross(axis).magnitude < EPS
            or (band.end - band.start).cross(axis).magnitude > EPS
            or abs(band.start.distance(band.end) - a.center.distance(b.center)) > EPS
        ):
            continue
        edges = {hash(edge) for i in band.faces for edge in shapes(faces[i][1], TopAbs_EDGE)}
        if all(end & edges for end in ends):
            yield band


@dataclass
class Gear:
    tip_body: object
    core: object
    origin: Vec3
    axis: Vec3
    data: dict
    bores: list

    def directions(self, req):
        if req.get("front") is not None:
            dirs = view_directions(req["front"], req["right"])
            if Vec3(dirs["front"][1]).distance(self.axis) > EPS:
                raise ValueError("指定视向与齿轮轴不一致，请取消固定视向或使图面向右方向沿齿轮轴。")
            return dirs
        # With a straight keyway, keep the axial cut perpendicular to the
        # keyway median plane so it meets both sides of the real bore.
        target = min(
            [Vec3(0, -1, 0), Vec3(1, 0, 0), Vec3(0, 0, 1)], key=lambda a: round(abs(a.dot(self.axis)), 9)
        )
        if self.bores:
            target = canonical(self.axis.cross(self.bores[0].start - self.origin))
        for _, face, surf, _ in face_info(self.core):
            if surf.GetType() != GeomAbs_Plane:
                continue
            n = Vec3(surf.Plane().Axis().Direction().Coord())
            if abs(n.dot(self.axis)) < EPS:
                props = GProp_GProps()
                BRepGProp.SurfaceProperties_s(face, props)
                r = Vec3(props.CentreOfMass().Coord()) - self.origin
                if abs(r.dot(n.cross(self.axis))) < EPS and abs(r.dot(n)) > EPS:
                    target = canonical(n)
                    break
        return view_directions(target - self.axis * target.dot(self.axis), self.axis)


def detect(faces, volume, design=None, right=None):
    rims = list(rim_candidates(faces))
    if len(rims) != 2:
        return None
    a, b = rims
    delta = b.center - a.center
    if (
        a.count != b.count
        or a.internal != b.internal
        or delta.magnitude <= EPS
        or max(abs(a.tip - b.tip), abs(a.root - b.root)) > EPS
    ):
        return None
    axis = canonical(delta)
    for rim in rims:
        normal = Vec3(faces[rim.index][2].Plane().Axis().Direction().Coord())
        if normal.cross(axis).magnitude > EPS or not repeating_profile(rim, axis):
            return None
    if axis.dot(delta) < 0:
        a, b = b, a
    # A hub covers part of the end face. Look from that end so its
    # shoulder is visible in the first-angle end view.
    reverse = axis.dot(Vec3(right)) < 0 if right is not None else faces[a.index][3] > faces[b.index][3] + EPS
    if reverse:
        a, b, axis = b, a, -axis
    width = delta.magnitude
    if right is not None and design is None and Vec3(right).cross(axis).magnitude > EPS:
        return None
    band = flank_faces(faces, a, b, axis, width)
    if not band:
        return None
    kind = "internal" if a.internal else "external"
    params = design or {}
    if params.get("kind", kind) != kind or params.get("teeth", a.count) != a.count:
        raise ValueError("齿轮内外齿类型或齿数与 STEP 不符。")
    module = params.get("module_mm")
    pitch = params.get("pitch_diameter_mm")
    if module is not None:
        if pitch is not None and abs(pitch - module * a.count) > EPS:
            raise ValueError("分度圆直径与模数、齿数不一致。")
        pitch = module * a.count
    if pitch is not None and not 2 * min(a.root, a.tip) + EPS < pitch < 2 * max(a.root, a.tip) - EPS:
        raise ValueError("分度圆直径必须位于实测齿顶圆与齿根圆之间。")
    tip_body, vtip = envelope(faces, (a, b), band, axis, width, a.tip)
    core, vroot = envelope(faces, (a, b), band, axis, width, a.root)
    if not (
        vroot < volume < vtip
        and math.isclose(vtip - vroot, math.pi * abs(a.tip**2 - a.root**2) * width, rel_tol=1e-7)
    ):
        raise ValueError("齿圈替换前后体积关系不成立。")
    bores = list(mounting_bores(faces, a, b, axis))
    return Gear(
        tip_body,
        core,
        a.center,
        axis,
        {
            "standard": "GB/T 4459.2-2003",
            "kind": kind,
            "teeth": a.count,
            "width_mm": width,
            "tip_diameter_mm": 2 * a.tip,
            "root_diameter_mm": 2 * a.root,
            "pitch_diameter_mm": pitch,
            "design": params,
            "axis": list(axis),
            "start_mm": list(a.center),
            "end_faces": [a.index, b.index],
            "tooth_faces": sorted(band),
            "land_radial_variation_mm": max(a.variation, b.variation),
            "tip_envelope_mm3": vtip,
            "root_envelope_mm3": vroot,
            "original_volume_mm3": volume,
        },
        bores,
    )
