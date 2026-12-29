"""Isolated regression fixtures. The physical dimensions here are never supplied to the planner."""

import math

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Transform,
)
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepLib import BRepLib
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.BRepPrimAPI import (
    BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakeCylinder,
    BRepPrimAPI_MakePrism,
    BRepPrimAPI_MakeTorus,
)
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound


def box(w, h, t, origin=(0, 0, 0)):
    return BRepPrimAPI_MakeBox(gp_Pnt(*origin), w, h, t).Shape()


def cylinder(x, y, z, r, h, axis=(0, 0, 1)):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(*axis)), r, h).Shape()


def cut(a, b):
    return BRepAlgoAPI_Cut(a, b).Shape()


def fuse(a, b):
    return BRepAlgoAPI_Fuse(a, b).Shape()


def flange(thread, bolts=0, crest=22):
    """A real helical groove and a control with six ordinary annular grooves."""
    part = fuse(cylinder(0, 0, 0, 30, 6), cylinder(0, 0, 6, 23, 15))
    part = fuse(part, cylinder(0, 0, 21, crest, 13))
    part = cut(cut(part, cylinder(0, 0, -1, 8, 36)), cylinder(0, 0, 30, 11, 5))
    if bolts:
        for i in range(bolts):
            angle = math.tau * i / bolts + 0.321
            part = cut(part, cylinder(26 * math.cos(angle), 26 * math.sin(angle), -1, 1.5, 8))
    else:
        for x in (-18, 18):
            for y in (-19, 19):
                part = cut(part, cylinder(x, y, -1, 2, 8))
    if not thread:
        for z in range(22, 33, 2):
            part = cut(part, cut(cylinder(0, 0, z, crest + 2, 1), cylinder(0, 0, z - 1, crest - 0.8, 3)))
        return part
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(), gp_Dir(0, 0, 1)), crest)
    path = Geom2d_Line(gp_Pnt2d(0, 22), gp_Dir2d(math.tau, 1.5))
    edge = BRepBuilderAPI_MakeEdge(path, surface, 0, 7 * math.hypot(math.tau, 1.5)).Edge()
    BRepLib.BuildCurves3d_s(edge, 1e-7)
    poly = BRepBuilderAPI_MakePolygon()
    for dr, dz in ((-0.8, -0.09), (-0.8, 0.09), (0.2, 0.66735), (0.2, -0.66735)):
        poly.Add(gp_Pnt(crest + dr, 0, 22 + dz))
    poly.Close()
    sweep = BRepOffsetAPI_MakePipeShell(BRepBuilderAPI_MakeWire(edge).Wire())
    sweep.SetMode(True)
    sweep.Add(poly.Wire())
    sweep.Build()
    if not sweep.IsDone() or not sweep.MakeSolid():
        raise RuntimeError("无法生成螺旋切削体。")
    return cut(part, sweep.Shape())


def plate(shift=0):
    p = box(94, 46, 7)
    for x in (12, 82):
        for y in (9, 37):
            p = cut(p, cylinder(x, y, -1, 3.5, 10))
    slot = fuse(
        fuse(box(18, 10, 10, (38 + shift, 18, -1)), cylinder(38 + shift, 23, -1, 5, 10)),
        cylinder(56 + shift, 23, -1, 5, 10),
    )
    return cut(p, slot)


def elbow(r):
    curve = BRepPrimAPI_MakeTorus(32.0, r, math.pi / 2).Shape()
    a = cylinder(32, -28, 0, r, 28, (0, 1, 0))
    b = cylinder(-16, 32, 0, r, 16, (1, 0, 0))
    return fuse(fuse(a, curve), b)


def rounded():
    block = box(72, 36, 7)
    maker = BRepFilletAPI_MakeFillet(block)
    edges = TopExp_Explorer(block, TopAbs_EDGE)
    added = set()
    while edges.More():
        edge = TopoDS.Edge(edges.Current())
        vertices = TopExp_Explorer(edge, TopAbs_VERTEX)
        points = []
        while vertices.More():
            pt = BRep_Tool.Pnt_s(TopoDS.Vertex(vertices.Current()))
            points.append(pt.Coord())
            vertices.Next()
        if points[0][:2] == points[1][:2] and points[0][:2] not in added:
            maker.Add(5.0, edge)
            added.add(points[0][:2])
        edges.Next()
    return maker.Shape()


def twin_slots():
    block = box(92, 56, 7)
    for y in (13, 38):
        slot = fuse(
            fuse(box(21, 8, 10, (27, y - 4, -1)), cylinder(27, y, -1, 4, 10)), cylinder(48, y, -1, 4, 10)
        )
        block = cut(block, slot)
    return block


def bevel():
    path = BRepBuilderAPI_MakePolygon()
    for x, y in [(0, 0), (60, 0), (60, 25), (52, 33), (0, 33)]:
        path.Add(gp_Pnt(x, y, 0))
    path.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(path.Wire()).Face(), gp_Vec(0, 0, 8)).Shape()


def rotate(shape):
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 2, 3)), 0.642)
    t.SetTranslationPart(gp_Vec(-125, 63, 32))
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def save(shape, path):
    unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    unify.Build()
    w = STEPControl_Writer()
    if (
        w.Transfer(unify.Shape(), STEPControl_AsIs) != IFSelect_RetDone
        or w.Write(str(path)) != IFSelect_RetDone
    ):
        raise RuntimeError("无法写入测试样件。")


def overlapping_boxes():
    builder, assembly = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(assembly)
    for start in (0, 8):
        builder.Add(assembly, box(10, 10, 10, (start, 0, 0)))
    return assembly


def four_rows():
    plate = box(128, 96, 8)
    for i, radius in enumerate((3, 4, 5, 6)):
        plate = cut(plate, cylinder(36, 12 + i * 24, -1, radius, 10))
    return plate


def chamfered_plate(w, h, t, c, d, rise=1):
    rim = BRepBuilderAPI_MakePolygon()
    for x, y in (
        (c, 0),
        (w - c, 0),
        (w, c * rise),
        (w, h - d * rise),
        (w - d, h),
        (c, h),
        (0, h - c * rise),
        (0, c * rise),
    ):
        rim.Add(gp_Pnt(x, y, 0))
    rim.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(rim.Wire()).Face(), gp_Vec(0, 0, t)).Shape()


def mounting_plate():
    """Eight counterbores, two blind holes, an oblong slot and four identical corner chamfers."""
    t = 16
    p = chamfered_plate(136, 76, t, 4, 4)
    for x in (14, 50, 86, 122):
        for y in (12, 64):
            p = cut(p, cylinder(x, y, -1, 3.5, t + 2))
            p = cut(p, cylinder(x, y, 10, 6, 7))
    for x in (14, 122):
        p = cut(p, cylinder(x, 38, 8, 5, 10))
    slot = fuse(
        fuse(box(42, 14, t + 2, (47, 31, -1)), cylinder(47, 38, -1, 7, t + 2)), cylinder(89, 38, -1, 7, t + 2)
    )
    return cut(p, slot)


def build(out):
    out.mkdir(parents=True, exist_ok=False)
    plain = box(60, 36, 12)
    eccentric = cut(plain, cylinder(14, 8, -1, 3, 14))
    for name, shape in [
        ("plain", plain),
        ("fractional", cut(box(61.24, 32.37, 6.35), cylinder(14.12, 7.63, -1, 2.25, 10))),
        ("half", box(60.005, 33.875, 4.125)),
        (
            "cross",
            cut(cut(box(60, 36, 20), cylinder(30, 18, -1, 6, 22)), cylinder(30, -1, 10, 3, 19, (0, 1, 0))),
        ),
        ("overlap", overlapping_boxes()),
        ("off", eccentric),
        ("four-rows", four_rows()),
        ("rotate", rotate(eccentric)),
        ("array-slot", plate()),
        ("shift-slot", plate(0.01)),
        ("mounting-plate", mounting_plate()),
        ("bevel", bevel()),
        ("mixed-corners", chamfered_plate(100, 60, 8, 4, 6)),
        ("inclined-corners", chamfered_plate(100, 60, 8, 4, 4, math.sqrt(3))),
        ("twin-slots", twin_slots()),
        ("blind", cut(plain, cylinder(21, 14, 5, 4.5, 10))),
        ("step", cut(cut(plain, cylinder(20, 15, -1, 3, 14)), cylinder(20, 15, 8, 6, 6))),
        ("bush", cut(cylinder(0, 0, -12, 11, 35), cylinder(0, 0, -14, 6, 38))),
        ("shaft", fuse(cylinder(0, 0, 0, 14, 12), cylinder(0, 0, 12, 8, 54))),
        ("tube", cut(elbow(6), elbow(4.5))),
        ("bar", elbow(4)),
        (
            "dense",
            cut(
                cut(cut(plain, cylinder(10, 10, -1, 2, 14)), cylinder(17, 16, -1, 2, 14)),
                cylinder(21, 23, -1, 2, 14),
            ),
        ),
        ("round", rounded()),
        ("rotate-slot", rotate(plate())),
        ("pair", cut(cut(plain, cylinder(15, 9, -1, 3, 14)), cylinder(42, 27, -1, 5, 14))),
        ("blind-bush", cut(cylinder(0, 0, 0, 12, 55), cylinder(0, 0, 35, 6, 22))),
        ("two", fuse(plain, box(10, 8, 16, (90, 0, 0)))),
    ]:
        save(shape, out / (name + ".step"))
