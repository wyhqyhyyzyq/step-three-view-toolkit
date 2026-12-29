"""Guarded planar cuts. Only exact line segments can be used as dimension witnesses."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, tau

from ezdxf.math import Vec2, Vec3
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.GeomAbs import GeomAbs_BSplineCurve, GeomAbs_Circle, GeomAbs_Line
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopoDS import TopoDS
from project_step import shapes
from shapely.geometry import MultiPolygon, Polygon

TOL = 1e-5
AREA_RTOL = 1e-4
DEFLECTION = 0.0015


@dataclass
class Boundary:
    points: list
    segments: list


@dataclass
class Region:
    rim: Boundary
    voids: list
    polygon: Polygon
    area: float
    deflection: float

    def __iter__(self):
        return iter(self.rim.points)

    def report(self):
        return {
            "kernel_mm2": self.area,
            "hatch_mm2": self.polygon.area,
            "relative_error": abs(self.area - self.polygon.area) / self.area,
            "inner_wires": len(self.voids),
            "sampling_target_mm": self.deflection,
            "nonlinear_edges": sum(seg[0] != "line" for r in [self.rim, *self.voids] for seg in r.segments),
            "outline_types": sorted({seg[0] for r in [self.rim, *self.voids] for seg in r.segments}),
        }


def sample_edge(edge, point, normal, tol):
    curve = BRepAdaptor_Curve(edge)
    start, end = curve.FirstParameter(), curve.LastParameter()
    kind = curve.GetType()
    # A two-pole, degree-one B-spline is exactly a straight segment. A visually
    # straight sampled curve with more poles is never promoted to a witness.
    straight = kind == GeomAbs_Line or (
        kind == GeomAbs_BSplineCurve
        and curve.Degree() == 1
        and curve.NbPoles() == 2
        and not curve.IsPeriodic()
    )
    if straight:
        sample = [point(curve.Value(t)) for t in (start, end)]
        segment = ("line", *sample)
    else:
        sampler = GCPnts_QuasiUniformDeflection(curve, tol)
        if not sampler.IsDone() or not 2 <= sampler.NbPoints() <= 100000:
            raise ValueError("Sampling not reliable")
        sample = [point(sampler.Value(i)) for i in range(1, sampler.NbPoints() + 1)]
        if kind == GeomAbs_Circle:
            arc = curve.Circle()
            center = point(arc.Location())
            radius = arc.Radius()
            if abs(abs(end - start) - tau) < 1e-8:
                segment = ("circle", center, radius)
            else:
                a, b = ((p - center).angle_deg for p in (sample[0], sample[-1]))
                if Vec3(arc.Axis().Direction().Coord()).dot(normal) < 0:
                    a, b = b, a
                segment = ("arc", center, radius, a, b)
        else:
            segment = ("polyline", sample)
    return sample, segment


def join_wall(first, second):
    """A seam can split a single straight wall. Never span a gap, a turn or a curve."""
    if first[0] != "line" or second[0] != "line":
        return False
    a, b, c, d = *first[1:], *second[1:]
    return (
        b.distance(c) < 1e-7
        and (b - a).dot(d - c) > 0
        and abs((b - a).det(d - c)) < 1e-9 * (b - a).magnitude * (d - c).magnitude
    )


def boundary(face, wire, o, x, y, tol):
    normal = x.cross(y)

    def point(p):
        q = Vec3(p.Coord()) - o
        if abs(q.dot(normal)) > TOL:
            raise ValueError("Point off section plane")
        return Vec2(q.dot(x), q.dot(y))

    walk = BRepTools_WireExplorer(wire, face)
    points = []
    segments = []
    while walk.More():
        edge = walk.Current()
        if BRep_Tool.Degenerated_s(edge):
            raise ValueError("Degenerate section edge")
        sample, segment = sample_edge(edge, point, normal, tol)
        if edge.Orientation() == TopAbs_REVERSED:
            sample.reverse()
            if segment[0] == "line":
                segment = ("line", *sample)
        vertex = point(BRep_Tool.Pnt_s(walk.CurrentVertex()))
        if sample[0].distance(vertex) > TOL or (points and sample[0].distance(points[-1]) > TOL):
            raise ValueError("Broken section wire")
        points.extend(sample if not points else sample[1:])
        segments.append(segment)
        walk.Next()
    if (
        len(segments) != len(shapes(wire, TopAbs_EDGE))
        or len(points) < 4
        or points[0].distance(points[-1]) > TOL
    ):
        raise ValueError("Open or incomplete wire")
    outline = []
    for seg in segments:
        if outline and join_wall(outline[-1], seg):
            seg = ("line", outline.pop()[1], seg[2])
        outline.append(seg)
    if len(outline) > 1 and join_wall(outline[-1], outline[0]):
        outline[0] = ("line", outline.pop()[1], outline[0][2])
    return Boundary(points[:-1], outline)


def region(face, o, x, y):
    outer = BRepTools.OuterWire_s(face)
    if outer.IsNull():
        raise ValueError("No outer boundary")
    inners = [TopoDS.Wire(w) for w in shapes(face, TopAbs_WIRE) if not w.IsSame(outer)]
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props, 1e-10, False)
    area = props.Mass()
    if not isfinite(area) or area <= 1e-9:
        raise ValueError("Invalid section area")
    for tol in (DEFLECTION, DEFLECTION / 5, DEFLECTION / 25, DEFLECTION / 125):
        rim = boundary(face, outer, o, x, y, tol)
        holes = [boundary(face, w, o, x, y, tol) for w in inners]
        polygon = Polygon(rim.points, [r.points for r in holes])
        if polygon.is_valid and abs(polygon.area - area) <= AREA_RTOL * area:
            return Region(rim, holes, polygon, area, tol)
    raise ValueError("Inconsistent material area")


def plane_regions(shape, o, x, y, size, *, strict=False, window=None):
    try:
        if max(abs(x.magnitude - 1), abs(y.magnitude - 1), abs(x.dot(y))) > 1e-9:
            raise ValueError("Invalid local axes")
        plane = gp_Pln(gp_Ax3(gp_Pnt(*o), gp_Dir(*x.cross(y)), gp_Dir(*x)))
        if window is None:
            surface = BRepBuilderAPI_MakeFace(plane, -size, size, -size, size).Face()
        else:
            wire = BRepBuilderAPI_MakePolygon()
            for p in window:
                wire.Add(gp_Pnt(*(o + x * p.x + y * p.y)))
            wire.Close()
            surface = BRepBuilderAPI_MakeFace(plane, wire.Wire()).Face()
        common = BRepAlgoAPI_Common(shape, surface)
        if not common.IsDone() or not BRepCheck_Analyzer(common.Shape()).IsValid():
            raise ValueError("Invalid intersection")
        regions = [region(TopoDS.Face(f), o, x, y) for f in shapes(common.Shape(), TopAbs_FACE)]
        if not regions or not MultiPolygon([r.polygon for r in regions]).is_valid:
            raise ValueError("No disjoint cut regions")
        if any(max(map(abs, r.polygon.bounds)) >= size - TOL for r in regions):
            raise ValueError("Section clipped by plane extent")
        return regions
    except (RuntimeError, ValueError):
        if strict:
            raise
        return []


def material(m, loops, offset, scale):
    hatches, lines, outline = [], [], []
    for region in loops:
        fill = m.add_hatch(dxfattribs={"layer": "HATCH", "color": 7})
        fill.set_pattern_fill("ANSI31", scale=0.8 / scale, color=7, style=0)
        hatches.append(fill.dxf.handle)
        for i, ring in enumerate([region.rim, *region.voids]):
            fill.paths.add_polyline_path([p + offset for p in ring.points], is_closed=True, flags=int(i == 0))
            for kind, *data in ring.segments:
                attr = {"layer": "SECTION"}
                if kind == "line":
                    a, b = data
                    entity = m.add_line(a + offset, b + offset, dxfattribs=attr)
                    lines.append((entity.dxf.handle, a, b))
                elif kind == "arc":
                    c, r, a, b = data
                    entity = m.add_arc(c + offset, r, a, b, dxfattribs=attr)
                elif kind == "circle":
                    c, r = data
                    entity = m.add_circle(c + offset, r, dxfattribs=attr)
                elif kind == "polyline":
                    entity = m.add_lwpolyline([p + offset for p in data[0]], dxfattribs=attr)
                else:
                    raise ValueError("Unsupported section edge")
                outline.append(entity.dxf.handle)
    return hatches, lines, outline


def verify_hatches(doc, sections, original):
    """Reconstruct every saved material face, subtracting the inner contours."""
    expected = {h for cut in sections for h in cut["hatches"]}
    if {e.dxf.handle for e in doc.modelspace().query("HATCH")} != expected:
        raise ValueError("断面填充对象不一致。")
    for cut in sections:
        for key, region in zip(cut["hatches"], cut["regions"], strict=True):
            hatch = doc.entitydb[key]
            rings = list(hatch.paths)
            if (
                hatch.dxf.hatch_style != 0
                or len(rings) != 1 + region["inner_wires"]
                or any(
                    not p.is_closed or bool(p.path_type_flags & 1) != (i == 0) for i, p in enumerate(rings)
                )
            ):
                raise ValueError("断面内外环或填充方式异常。")
            for path, reference in zip(rings, original.entitydb[key].paths, strict=True):
                if len(path.vertices) != len(reference.vertices) or any(
                    Vec2(a).distance(Vec2(b)) > TOL or a[2] != b[2]
                    for a, b in zip(path.vertices, reference.vertices, strict=True)
                ):
                    raise ValueError("断面填充边界位置发生变化。")
            paths = [[v[:2] for v in p.vertices] for p in rings]
            area = region["kernel_mm2"]
            poly = Polygon(paths[0], paths[1:])
            if not poly.is_valid or abs(poly.area - area) > AREA_RTOL * area:
                raise ValueError("断面填充面积与实体不符。")
