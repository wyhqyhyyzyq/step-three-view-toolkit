"""Public-data-free geometry checks. Run in a source tree or unpacked professional edition."""

import json
import math
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.TopoDS import TopoDS_Compound

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "extras" / "sldprt"
if MODULE.is_dir():
    sys.path.insert(0, str(MODULE))
    from sldprt_geometry import compare_steps, inspect_step


def box():
    return BRepPrimAPI_MakeBox(100, 50, 10).Shape()


def cylinder(x, y, z, r):
    axis = gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeCylinder(axis, r, 14).Shape()


def blind(x, y):
    return BRepAlgoAPI_Cut(box(), cylinder(x, y, 5, 25.4 / 6)).Shape()


def slotted(y):
    tool = BRepPrimAPI_MakeBox(gp_Pnt(15, y - 4, -2), 40, 8, 14).Shape()
    for x in (15, 55):
        tool = BRepAlgoAPI_Fuse(tool, cylinder(x, y, -2, 4)).Shape()
    return BRepAlgoAPI_Cut(box(), tool).Shape()


def compound(*bodies):
    builder, result = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(result)
    for body in bodies:
        builder.Add(result, body)
    return result


@unittest.skipUnless(MODULE.is_dir(), "专业版离线转换几何检查")
class GeometryTests(unittest.TestCase):
    def setUp(self):
        work = ROOT / "work"
        work.mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=work)
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def save(self, name, shape):
        path = self.directory / (name + ".step")
        writer = STEPControl_Writer()
        self.assertEqual(writer.Transfer(shape, STEPControl_AsIs), IFSelect_RetDone)
        self.assertEqual(writer.Write(str(path)), IFSelect_RetDone)
        return path

    def compare(self, a, b):
        data = compare_steps(self.save("a", a), self.save("b", b))
        json.dumps(data, allow_nan=False)
        return data

    def test_direct_rigid_motion(self):
        part = blind(20, 15)
        tr = gp_Trsf()
        tr.SetRotation(gp_Ax1(gp_Pnt(), gp_Dir(1, 2, 3)), 0.39)
        tr.SetTranslationPart(gp_Vec(21, 35, -15))
        moved = BRepBuilderAPI_Transform(part, tr, True).Shape()
        result = self.compare(part, moved)
        self.assertTrue(result["accepted"], result)
        self.assertTrue(result["pairs"][0]["both_cuts_empty"])
        self.assertTrue(result["warnings"])
        self.assertAlmostEqual(result["left"]["bodies"][0]["full_bores"][0]["diameter_mm"], 25.4 / 3)

    def test_equal_volume_different_position_and_mirror(self):
        for x in (20.00002, 22, 80):
            with self.subTest(x=x):
                result = self.compare(blind(20, 15), blind(x, 15))
                self.assertLess(result["volume_relative_delta"], 1e-10)
                self.assertLess(max(result["unaligned_bbox_delta_mm"]), 1e-6)
                self.assertFalse(result["accepted"], result)

    def test_real_slot_including_split_end(self):
        result = self.compare(slotted(15), slotted(15))
        self.assertTrue(result["accepted"], result)
        slot, = result["left"]["bodies"][0]["rounded_slots"]
        self.assertAlmostEqual(slot["width_mm"], 8)
        self.assertAlmostEqual(slot["length_mm"], 48)
        self.assertFalse(self.compare(slotted(15), slotted(16))["accepted"])

    def test_wrong_pitch_despite_same_volume_centroid_and_extents(self):
        def pair(span):
            block = box()
            for x in (50 - span / 2, 50 + span / 2):
                block = BRepAlgoAPI_Cut(block, cylinder(x, 25, -1, 4)).Shape()
            return block

        result = self.compare(pair(20), pair(24))
        centers = [result[k]["bodies"][0]["center_mm"] for k in ("left", "right")]
        self.assertLess(math.dist(*centers), 1e-6)
        self.assertLess(result["volume_relative_delta"], 1e-10)
        self.assertLess(max(result["unaligned_bbox_delta_mm"]), 1e-6)
        self.assertFalse(result["accepted"])
        self.assertIn("full_bores", result["warnings"][0])

    def test_unexpected_length_unit(self):
        path = self.save("scaled", box())
        raw = path.read_bytes()
        self.assertIn(b"SI_UNIT(.MILLI.,.METRE.)", raw)
        path.write_bytes(raw.replace(b"SI_UNIT(.MILLI.,.METRE.)", b"SI_UNIT($,.METRE.)"))
        result = inspect_step(path)
        self.assertFalse(result["accepted"])
        self.assertIn("单位", result["warnings"][0])

    def test_solid_order_and_overlap(self):
        part = cylinder(120, 30, 0, 5)
        result = self.compare(compound(box(), part), compound(part, box()))
        self.assertTrue(result["accepted"], result)
        self.assertEqual(len(result["pairs"]), 2)
        self.assertAlmostEqual(result["left"]["volume_mm3"], 50000 + 350 * math.pi)
        self.assertFalse(self.compare(box(), compound(box(), part))["accepted"])
        for x in (50, 103, 105):
            with self.subTest(x=x):
                invalid = inspect_step(self.save("overlap", compound(box(), cylinder(x, 20, 0, 5))))
                self.assertFalse(invalid["accepted"], invalid)
                self.assertIsNone(invalid["volume_mm3"])

    def test_corrupt_data(self):
        broken = self.directory / "corrupt.step"
        broken.write_bytes(b"INVALID")
        result = compare_steps(self.save("valid", box()), broken)
        self.assertFalse(result["accepted"])
        self.assertTrue(result["left"]["valid"])
        self.assertFalse(result["right"]["valid"])
        self.assertTrue(result["warnings"])

    def test_identical_readbacks_with_unresolved_integration_error(self):
        from project_step import read_step

        path = self.save("cube", box())
        shape, units, bodies = read_step(path)
        bodies[0]["estimated_relative_integration_error"] = 1e-7
        with patch("sldprt_geometry.read_step", return_value=(shape, units, bodies)):
            result = compare_steps(path, path)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["volume_delta_mm3"], 0)
        self.assertIn("积分", result["warnings"][0])


if __name__ == "__main__":
    unittest.main()
