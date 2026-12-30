"""Independent analytic test parts. Straight flanks exercise representation, not tooth manufacture."""

import hashlib
import json
import math
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import ezdxf
from ezdxf.disassemble import recursive_decompose
from ezdxf.math import Vec2
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Transform,
)
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Ax1, gp_Dir, gp_Trsf
from OCP.TopoDS import TopoDS
from test_models import (
    BRepBuilderAPI_MakeFace,
    BRepPrimAPI_MakePrism,
    box,
    cut,
    cylinder,
    fuse,
    gp_Pnt,
    gp_Vec,
    rotate,
    save,
)

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))
from automatic import auto_job
from gear_drawing import verify_gear
from job import read
from section_visibility import uncovered
from sections import draw


def wheel(internal=False, z=24, damaged=False, key=False, notch=False, twist=False, rim=9):
    # Keep the two circular lands exact; no nominal pitch information in the STEP.
    wire = BRepBuilderAPI_MakeWire()

    def point(t, r):
        a = t * math.tau / z
        return gp_Pnt(r * math.cos(a), r * math.sin(a), 0)

    for i in range(z):
        r = z + 2.5 if internal else z + 2
        if damaged and i == z - 1:
            r -= 0.25
        lo = z - 2 if internal else z - 2.5
        a, b, c, d = point(i - 0.1, r), point(i + 0.1, r), point(i + 0.35, lo), point(i + 0.65, lo)
        r_next = z + (2.5 if internal else 2) - (0.25 if damaged and i == z - 2 else 0)
        flank = [BRepBuilderAPI_MakeEdge(b, c)]
        if notch and i == z - 1:
            p = point(i + 0.16, z)
            flank = [BRepBuilderAPI_MakeEdge(b, p), BRepBuilderAPI_MakeEdge(p, c)]
        for edge in (
            BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(a, point(i, r), b).Value()),
            *flank,
            BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(c, point(i + 0.5, lo), d).Value()),
            BRepBuilderAPI_MakeEdge(d, point(i + 0.9, r_next)),
        ):
            wire.Add(edge.Edge())
    if twist:
        move = gp_Trsf()
        move.SetRotation(gp_Ax1(gp_Pnt(), gp_Dir(0, 0, 1)), 0.05)
        move.SetTranslationPart(gp_Vec(0, 0, 12))
        other = BRepBuilderAPI_Transform(wire.Wire(), move, True).Shape()
        loft = BRepOffsetAPI_ThruSections(True, True)
        loft.CheckCompatibility(False)
        loft.AddWire(wire.Wire())
        loft.AddWire(TopoDS.Wire(other))
        return loft.Shape()
    disk = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire()).Face(), gp_Vec(0, 0, 12)).Shape()
    if internal:
        return cut(cylinder(0, 0, 0, z + rim, 12), disk)
    body = cut(fuse(disk, cylinder(0, 0, 0, 14, 18)), cylinder(0, 0, -1, 7, 21))
    return cut(body, box(4, 9, 20, (-2, 0, -1))) if key else body


def obscured_wheel():
    return cut(fuse(wheel(), cylinder(0, 0, 15, 34, 3)), cylinder(0, 0, -1, 7, 25))


class GearDrawings(unittest.TestCase):
    def run_part(self, body, **extras):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        dest = Path(temp.name)
        source = dest / "part.step"
        save(body, source)
        out = dest / "stage"
        out.mkdir()
        auto_job({"source": source, "mode": "professional", **extras}, out)
        self.scale = read(out / "sheet_data.json")["scale"]
        self.review = read(out / "review.json")
        self.stage = out
        self.file = ezdxf.readfile(out / "sheet.dxf")
        self.items = read(out / "dimensions.json")["items"]
        self.labels = [i["displayed"][0] for i in self.items]
        return self.review.get("gear")

    def check_openings(self, ends, spans):
        sec = self.review["section"]
        self.assertEqual(sec["kind"], "section_view")
        base = Vec2(sec["offset_mm"])
        lines = []
        for handle in sec["rear_visible"]:
            edge = self.file.entitydb[handle]
            self.assertEqual(edge.dxf.layer, "SECTION")
            if edge.dxftype() == "LINE":
                lines.append((Vec2(edge.dxf.start) - base, Vec2(edge.dxf.end) - base))
        for x in ends:
            for lo, hi in spans:
                self.assertFalse(uncovered(Vec2(x, lo), Vec2(x, hi), lines))

    def test_external(self):
        g = self.run_part(wheel(), gear={"module_mm": 2})
        self.assertEqual(g["kind"], "external")
        self.assertEqual(g["teeth"], 24)
        self.assertAlmostEqual(g["tip_diameter_mm"], 52)
        self.assertAlmostEqual(g["root_diameter_mm"], 43)
        self.assertCountEqual(self.labels, ["Ø52.00", "Ø14.00", "Ø28.00", "12.00", "18.00"])
        self.check_view(g)
        # The drawing axis can point either way. The hub extends past one tooth face.
        sec = self.review["section"]
        ends = [(z - sec["origin_3d"][2]) * sec["screen_right"][2] for z in (0, 18)]
        self.check_openings(ends, [(-7, 7)])

    def test_internal_odd_rotated(self):
        g = self.run_part(rotate(wheel(True, 35)), gear={"module_mm": 2, "teeth": 35})
        self.assertEqual(g["kind"], "internal")
        self.assertAlmostEqual(g["tip_diameter_mm"], 66)
        self.assertAlmostEqual(g["root_diameter_mm"], 75)
        self.assertCountEqual(self.labels, ["Ø66.00", "Ø88.00", "12.00"])
        self.check_view(g)

    def mounting_pattern(self, rim):
        ring = wheel(True, 36, rim=rim)
        # The holes lie in the rim, outside the root circle. Rotate the
        # pattern away from the file axes, so A-A must follow a real bore.
        for i in range(6):
            angle = math.radians(13 + i * 60)
            ring = cut(ring, cylinder(42 * math.cos(angle), 42 * math.sin(angle), -1, 2, 14))
        g = self.run_part(ring, gear={"kind": "internal", "module_mm": 2, "pressure_angle_deg": 20})
        self.check_view(g)
        self.check_openings((0, 12), [(-34, 34), (-44, -40), (40, 44)])
        radius = 36 + rim
        self.assertCountEqual(
            self.labels, ["6×Ø4.00 EQS", "Ø84.00", "30.00°", "Ø68.00", f"Ø{2 * radius:.2f}", "12.00"]
        )
        self.assertAlmostEqual(self.review["section"]["material_area_mm2"], 2 * 12 * (radius - 38.5 - 4))
        self.assertEqual(self.review["dimension_count"], 6)
        self.assertEqual(self.review["unplaced_count"], 0)
        for key in ("leader_crossing", "linear_crossing", "arrow_obstruction"):
            self.assertEqual(self.review[key + "_count"], 0)
            self.assertEqual(self.review[key + "s"], [])

        # Independently reopen the group, the concentric rim and the INSERT's filled arrow.
        [item] = [d for d in self.items if d["feature"].endswith(" 孔组分布圆")]
        self.assertEqual(item["displayed"], ["Ø84.00"])
        guide = self.file.entitydb[item["bolt_circle"]["circle"]]
        self.assertAlmostEqual(guide.dxf.radius, 42)
        center = guide.dxf.center
        [outer] = [
            edge for edge in self.file.modelspace().query('CIRCLE[layer=="OUTLINE"]')
            if edge.dxf.center.isclose(center) and math.isclose(edge.dxf.radius, radius)
        ]
        dim = self.file.entitydb[item["dimension_handle"]]
        [solid] = [e for e in recursive_decompose([dim]) if e.dxftype() == "SOLID"]
        a, tip, b = solid.vertices()
        base = a.lerp(b)
        self.assertAlmostEqual(tip.distance(center), guide.dxf.radius)
        self.assertAlmostEqual(tip.distance(base) * self.scale, 4)
        self.assertAlmostEqual((base.distance(center) - tip.distance(center)) * self.scale, 4)
        return item, outer, tip.distance(center), base.distance(center)

    def test_internal_mounting_pattern(self):
        item, outer, tip, base = self.mounting_pattern(9)
        self.assertAlmostEqual(self.scale, 0.5)
        self.assertLess(tip, outer.dxf.radius)
        self.assertLess(outer.dxf.radius, base)
        self.assertEqual(self.review["outline_obstruction_count"], 1)
        [hit] = self.review["outline_obstructions"]
        self.assertEqual((hit["kind"], hit["sheet"]), ("outline", "sheet"))
        self.assertEqual(hit["handles"], [item["dimension_handle"]])
        self.assertEqual(hit["features"], [item["feature"]])
        self.assertEqual(hit["displayed"], [item["displayed"]])
        self.assertEqual(hit["outlines"], [outer.dxf.handle])
        self.assertEqual(self.review["coverage_gaps"], [
            f"sheet.dxf 轮廓穿入箭头 [{outer.dxf.handle}]待核 {item['feature']} Ø84.00 [{item['dimension_handle']}]"
        ])
        self.assertEqual(self.review["dxf_dimension_clearance_check"], "review_required")
        self.assertEqual(self.review["draft_state"], "partial")

    def test_internal_mounting_pattern_with_clear_rim(self):
        _, outer, _, base = self.mounting_pattern(29)
        self.assertLess(base, outer.dxf.radius)
        self.assertEqual(self.review["outline_obstruction_count"], 0)
        self.assertEqual(self.review["outline_obstructions"], [])
        self.assertEqual(self.review["coverage_gaps"], [])
        self.assertEqual(self.review["dxf_dimension_clearance_check"], "passed")
        self.assertEqual(self.review["draft_state"], "ready_for_review")

    def test_key_and_design(self):
        g = self.run_part(wheel(key=True), gear={"pitch_diameter_mm": 48, "pressure_angle_deg": 20})
        self.assertIn("4.00", self.labels)
        self.assertIn("16.00", self.labels)
        self.check_view(g)
        self.assertEqual(self.review["unplaced_count"], 0)
        self.assertLess(self.review["section"]["material_difference_mm2"], 1e-6)
        self.assertAlmostEqual(self.review["section"]["material_area_mm2"], 2 * (12 * 14.5 + 6 * 7))

    def test_without_design_data(self):
        g = self.run_part(wheel(True, 36))
        self.assertEqual(self.review["draft_state"], "partial")
        self.assertIsNone(g["pitch_diameter_mm"])
        self.assertFalse(self.file.modelspace().query('*[layer=="GEAR_PITCH"]'))
        labels = [t.dxf.text for t in self.file.modelspace().query("TEXT")]
        self.assertIn("分度圆待核", labels)
        self.assertTrue(any("疑似" in s for s in labels))
        self.assertFalse(any("m =" in s or "α =" in s or "x =" in s for s in labels))

    def test_fixed_view_and_line_checks(self):
        g = self.run_part(
            wheel(), gear={"module_mm": 2, "pressure_angle_deg": 20}, front=[0, 1, 0], right=[0, 0, 1]
        )
        self.assertEqual(g["axis"], [0, 0, 1])
        self.check_view(g)
        ent = self.file.modelspace().query('CIRCLE[layer=="GEAR_PITCH"]')[0]
        ent.dxf.linetype = "Continuous"
        with self.assertRaises(ValueError):
            verify_gear(self.file, g)
        ent.dxf.linetype = "BYLAYER"
        scale = ent.dxf.ltscale
        ent.dxf.ltscale *= 5
        with self.assertRaises(ValueError):
            verify_gear(self.file, g)
        ent.dxf.ltscale = scale
        self.file.entitydb[g["root_lines"][0]].dxf.lineweight = 25
        with self.assertRaises(ValueError):
            verify_gear(self.file, g)

    def check_view(self, g):
        self.assertTrue(self.review["first_angle"])
        self.assertTrue(self.review["manual_review_required"])
        self.assertFalse(self.review["model_association_verified"])
        self.assertTrue(all(d["points_verified"] for d in self.items))
        self.assertEqual(g["pitch_diameter_mm"], 2 * g["teeth"])
        self.assertEqual(self.review["section_count"], 1)
        self.assertEqual(self.file.units, 4)
        self.assertLess(g["root_envelope_mm3"], self.review["net_volume_mm3"])
        self.assertGreater(g["tip_envelope_mm3"], self.review["net_volume_mm3"])
        self.assertFalse(self.file.audit().has_errors)
        model = self.file.modelspace()
        self.assertEqual(len(model.query('CIRCLE[layer=="GEAR_PITCH"]')), 1)
        self.assertEqual(len(model.query('LINE[layer=="GEAR_PITCH"]')), 6)
        self.assertEqual(len(model.query('CIRCLE[layer=="GEAR_ROOT"]')), 1)
        self.assertTrue(g["verified"])

    def test_invalid_design_is_rejected(self):
        for spec in [
            {"module_mm": 3},
            {"teeth": 25},
            {"kind": "internal"},
            {"module_mm": 2, "pitch_diameter_mm": 49},
        ]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                self.run_part(wheel(), gear=spec)
        with self.assertRaises(ValueError):
            self.run_part(wheel(damaged=True), gear={"module_mm": 2})
        with self.assertRaises(ValueError):
            self.run_part(wheel(notch=True), gear={"module_mm": 2})
        with self.assertRaises(ValueError):
            self.run_part(cylinder(0, 0, 0, 25, 8), gear={"module_mm": 2})
        with self.assertRaises(ValueError):
            self.run_part(wheel(), gear={"module_mm": 2}, front=[0, 1, 0], right=[1, 0, 0])

    def test_twisted_teeth_are_not_treated_as_spur(self):
        with self.assertRaisesRegex(ValueError, "完整直齿圆柱齿轮"):
            self.run_part(wheel(twist=True), gear={"module_mm": 2})

    def test_unconfirmed_envelope_keeps_ordinary_projection(self):
        with patch("gear_geometry.detect", side_effect=ValueError("齿圈替换前后体积关系不成立。")):
            self.assertIsNone(self.run_part(box(30, 20, 10)))
        self.assertEqual(self.review["draft_state"], "partial")
        self.assertTrue(any("保留原轮廓" in g for g in self.review["coverage_gaps"]))
        self.assertCountEqual(self.labels, ["10.00", "20.00", "30.00"])

    def test_axial_hlr_failure_obeys_design_contract(self):
        with patch("sections.retained_edges", side_effect=RuntimeError("HLR")):
            with self.assertRaisesRegex(ValueError, "剖切后"):
                self.run_part(wheel(), gear={"module_mm": 2})
            # A second failure on the original solid must also stop publication.
            with self.assertRaisesRegex(ValueError, "剖切后"):
                self.run_part(wheel())
        with patch("gear_drawing.prepare_cut", side_effect=ValueError("剖切后 HLR 失败")):
            self.assertIsNone(self.run_part(wheel()))
            self.assertTrue(any("回退普通三视图" in g and "HLR" in g for g in self.review["coverage_gaps"]))
            self.assertTrue(all(s["kind"] == "section_view" for s in self.review["sections"]))

    def test_missing_section_is_a_controlled_error(self):
        with patch("gear_drawing.draw", return_value=None):
            with self.assertRaisesRegex(ValueError, "齿轮轴向剖面超出可用图幅或剖切方向不符。"):
                self.run_part(wheel(), gear={"module_mm": 2})

    def test_section_must_fit_the_teeth_as_well_as_the_root(self):
        # At this scale the root reaches 113.875 mm, but the tooth tip
        # reaches 119.5 mm, inside the caption reserve (129 - 10).
        with patch("job.drawing_scale", return_value=1.25):
            with self.assertRaisesRegex(ValueError, "齿轮轴向剖面超出可用图幅"):
                self.run_part(wheel(), gear={"module_mm": 2})

    def test_flange_obscuring_teeth_falls_back_only_without_design(self):
        body = obscured_wheel()
        self.assertIsNone(self.run_part(body))
        self.assertTrue(any("回退普通三视图" in g and "齿顶圆" in g for g in self.review["coverage_gaps"]))
        self.assertEqual(self.review["draft_state"], "partial")
        self.assertNotEqual(self.review["view_choice"]["method"], "spur gear")
        self.assertIn("quiddity", self.review["engines"])
        self.assertFalse(any(layer.dxf.name.startswith("GEAR_") for layer in self.file.layers))
        self.assertTrue(any(t.dxf.text == "机械零件三视图" for t in self.file.modelspace().query("TEXT")))
        with self.assertRaisesRegex(ValueError, "齿顶圆"):
            self.run_part(body, gear={"module_mm": 2})

    def test_implicit_empty_or_overflowing_section_restarts_from_source(self):
        # Shift only the cut on paper. The real section fits at both stations,
        # but the real tips would reach 45.25 or 119.25 mm respectively.
        for station in (None, 71.25, 93.25):
            def at_limit(doc, cut, scale, letter, cy, caption, lettering):
                if station is not None:
                    return draw(doc, cut, scale, letter, station, caption, lettering)

            with self.subTest(station=station), patch("gear_drawing.draw", side_effect=at_limit):
                self.assertIsNone(self.run_part(wheel()))
                reason = "剖切方向不符" if station is None else "齿顶超出剖面范围"
                self.assertTrue(any(reason in g and "回退普通三视图" in g for g in self.review["coverage_gaps"]))
                self.assertIn("quiddity", self.review["engines"])
                self.assertFalse(any(p.is_dir() for p in self.stage.iterdir()))
                for name in ("geometry.json", "sheet_data.json", "review.json"):
                    self.assertNotIn("gear", read(self.stage / name))
                for name in ("projection.dxf", "base.dxf", "sheet.dxf"):
                    doc = ezdxf.readfile(self.stage / name)
                    self.assertFalse(any(layer.dxf.name.startswith("GEAR_") for layer in doc.layers))
                    self.assertFalse(any("齿轮" in t.dxf.text for t in doc.modelspace().query("TEXT")))

    def test_failed_gear_projection_obeys_the_same_contract(self):
        with patch("gear_drawing.projections", side_effect=ValueError("齿圈投影不完整")):
            self.assertIsNone(self.run_part(wheel()))
            self.assertTrue(any("回退普通三视图" in g and "齿圈投影不完整" in g for g in self.review["coverage_gaps"]))
            with self.assertRaisesRegex(ValueError, "齿圈投影不完整"):
                self.run_part(wheel(), gear={"module_mm": 2})


class GearTransport(unittest.IsolatedAsyncioTestCase):
    async def test_mcp_design_and_rejection(self):
        from mcp.client.stdio import stdio_client

        from mcp import ClientSession, StdioServerParameters

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "gear.step"
            save(wheel(True, 36), path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            params = StdioServerParameters(
                command=sys.executable,
                cwd=str(root),
                args=["-B", str(Path(__file__).with_name("server.py").resolve()), "--workspace", str(root)],
                env={
                    k: v
                    for k, v in os.environ.items()
                    if k in {"TEMP", "TMP", "PYTHONIOENCODING", "PYTHONUTF8"}
                },
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
                await session.initialize()
                tool = next(t for t in (await session.list_tools()).tools if t.name == "cad_auto_three_view")
                self.assertIn("gear", tool.inputSchema["properties"])
                req = {
                    "source": path.name,
                    "mode": "quote",
                    "gear": {"kind": "internal", "teeth": 36, "pressure_angle_deg": 20, "module_mm": 2},
                }
                result = await session.call_tool(tool.name, req)
                self.assertFalse(result.isError, result.content)
                info = result.structuredContent or json.loads(result.content[0].text)
                self.assertEqual(info["source_sha256"], digest)
                self.assertEqual(info["status"], "review_required")
                report = read(root / info["files"]["review.json"])
                self.assertEqual(report["gear"]["pitch_diameter_mm"], 72)
                self.assertEqual(report["gear"]["kind"], "internal")
                self.assertTrue(report["gear"]["verified"])
                before = set((root / "output").iterdir())
                for bad in ({"teeth": 37}, {"module_mm": -1}, {"kind": "helical"}, {"angle": 20}):
                    denied = await session.call_tool(tool.name, {**req, "gear": bad})
                    self.assertTrue(denied.isError)
                # A valid explicit design can still fail late, after gear projection.
                blocked = root / "flange.step"
                save(obscured_wheel(), blocked)
                snapshot = {p: hashlib.sha256(p.read_bytes()).digest()
                            for p in (root / "output").rglob("*") if p.is_file()}
                denied = await session.call_tool(tool.name, {
                    **req, "source": blocked.name, "gear": {"module_mm": 2},
                })
                self.assertTrue(denied.isError)
                self.assertIn("齿顶圆", denied.content[0].text)
                self.assertEqual(snapshot, {p: hashlib.sha256(p.read_bytes()).digest()
                                            for p in (root / "output").rglob("*") if p.is_file()})
                self.assertEqual(before, set((root / "output").iterdir()))
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
