"""Machined features must survive STEP export and editable DXF read-back."""

import math
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import ezdxf
from ezdxf.math import Vec2, Vec3
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from test_models import box, chamfered_plate, cut, cylinder, four_rows, fuse, rotate, save
from test_models import flange as threaded_flange

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))
from annotation import create, verify, witness
from automatic import auto_job, reconcile_features
from job import detail_scale, draw_frame, read
from recognition import advise
from section_visibility import uncovered, verify_walls
from thread_views import verify_threads


class DrawingWitnesses(unittest.TestCase):
    def test_focus_diameter_does_not_clear_incomplete_pocket(self):
        rows = [{"id": "pockets/0", "family": "pockets"}, {"id": "holes/0", "family": "holes"}]
        main = [{"feature": "pockets/0 腔长"}]
        extra = {"features": ["pockets/0 腔宽"]}
        focus = {"features": ["holes/0 孔径"]}
        pocket = "pockets/0 特征需单独复核"
        hidden = "holes/0 未找到沿孔轴的等径可见整圆，需辅助视图"
        depth = "holes/0 孔深待核"
        gaps = [pocket, hidden, depth]
        reconcile_features(rows, main, extra, focus, gaps)
        self.assertEqual(gaps, [pocket, depth])
        extra["features"].append("pockets/0 腔深")
        gaps = [pocket, hidden, depth]
        reconcile_features(rows, main, extra, None, gaps)
        self.assertEqual(gaps, [hidden, depth])

    def test_detail_allowance_is_in_paper_mm(self):
        def scale(width, height, depth):
            cut = SimpleNamespace(parent=SimpleNamespace(scale=0.5), height=depth / 2, vertical=True,
                                  bounds=lambda: SimpleNamespace(size=SimpleNamespace(x=30)))
            return detail_scale(width, height, [cut, cut])

        for delta, expected in ((0, 1), (1e-10, 1), (1e-6, 1), (1.1e-6, 0.5)):
            with self.subTest(delta=delta):
                self.assertEqual(scale(100, 80, 80 + delta), expected)
                self.assertEqual(scale(143 + delta, 80, 30), expected)
                self.assertEqual(scale(100, 164 + delta, 30), expected)
        self.assertEqual(scale(71.5 + 0.4e-6, 50, 30), 2)
        self.assertEqual(scale(71.5 + 0.6e-6, 50, 30), 1)

    def test_slot_semicircle_error_in_mm(self):
        from annotation import TOL, verify_features
        from selection import Selection

        for radius in (0.5, 9.525, 100):
            doc = ezdxf.new()
            model = doc.modelspace()
            left = model.add_arc((0, 0), radius, 90, 270)
            right = model.add_arc((20, 0), radius, 270, 90)
            view = SimpleNamespace(name="front", scale=1, point=Vec2, arcs=[left, right])
            params = dict(end_lo=(-radius, 0), end_hi=(20 + radius, 0), length=20 + 2 * radius,
                          width=2 * radius, d_lo=0, d_hi=5)
            row = {"id": "slots/0", "parameters": params}
            record = {"slot_ends": [left.dxf.handle, right.dxf.handle]}
            for factor in (-1.01, -0.99, 0.99, 1.01):
                left.dxf.start_angle = 90 + math.degrees(factor * TOL / radius)
                with self.subTest(radius=radius, factor=factor), patch("selection.measured_slot", return_value=row):
                    selection = Selection(doc, {"front": view}, {})
                    self.assertEqual(selection.slot(row, []), abs(factor) < 1)
                    if abs(factor) < 1:
                        verify_features(doc, record, "vertical", 2 * radius)
                    else:
                        with self.assertRaisesRegex(ValueError, "半圆"):
                            verify_features(doc, record, "vertical", 2 * radius)

    def test_slot_width_requires_both_poles_on_one_end(self):
        from annotation import TOL
        from selection import Selection

        r = 9.525
        angle = math.degrees(TOL / r)
        # Start trim on the low end, start/end trim on the high end, width witness.
        cases = [(0, 0, 0, 1), (0.99, 0, 0, 1), (0, 0.99, 0, 0), (0, 0, 0.99, 0),
                 (0.99, 0.99, 0, None), (0.99, 0, 0.99, None), (0, -0.99, 0, 1),
                 (0, 1.01, 0, "reject"), (0, 0, -1.01, "reject")]
        for vertical in (False, True):
            u = Vec2(0, 1) if vertical else Vec2(1, 0)
            origin = Vec2(100, 100)
            start = 0 if vertical else 270
            opposite = (start + 180) % 360
            params = dict(end_lo=origin - u * r, end_hi=origin + u * (20 + r),
                          length=20 + 2 * r, width=2 * r, d_lo=0, d_hi=5)
            row = {"id": "slots/0", "parameters": params}
            for low, high, end, expected in cases:
                with self.subTest(vertical=vertical, low=low, high=high, end=end):
                    doc = ezdxf.new("R2018")
                    draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 0}, 1, True)
                    model = doc.modelspace()
                    arcs = [model.add_arc(origin, r, opposite + low * angle, start),
                            model.add_arc(origin + 20 * u, r, start + high * angle, opposite - end * angle)]
                    view = SimpleNamespace(name="front", scale=1, point=Vec2, arcs=arcs)
                    sel = Selection(doc, {"front": view}, {})
                    with patch("selection.measured_slot", return_value=row):
                        self.assertEqual(sel.slot(row, []), expected != "reject")
                    if expected == "reject":
                        self.assertFalse(sel.items)
                        continue
                    self.assertEqual(sel.items[0]["feature"], "slots/0 槽长")
                    self.assertEqual(len(sel.located["front"]), 1)
                    if expected is None:
                        self.assertEqual(len(sel.items), 1)
                        self.assertEqual(sel.gaps, ["slots/0 槽宽 缺少可见几何引用"])
                        continue
                    width = sel.items[1]
                    handle = arcs[expected].dxf.handle
                    self.assertEqual((width["edge_a"], width["edge_b"]), (handle, handle))
                    width["paper_at_mm"] = [150, 150]
                    width["dimension_handle"] = create(doc, width, 1).dxf.handle
                    with TemporaryDirectory() as tmp:
                        path = Path(tmp) / "slot.dxf"
                        doc.saveas(path)
                        saved = ezdxf.readfile(path)
                    verify(saved, width)
                    self.assertEqual(width["displayed"], ["19.05"])
                    # Shift a valid half-turn off one pole without changing its radius or span.
                    ref = saved.entitydb[handle].dxf
                    ref.start_angle += 2 * angle
                    ref.end_angle += 2 * angle
                    with self.assertRaisesRegex(ValueError, "参考点"):
                        verify(saved, width)

    def test_intersection_polyline_after_save(self):
        from section_visibility import draw_rear, verify_rear

        doc = ezdxf.new("R2018")
        offset = Vec2(304, 59)
        points = [Vec2(13, 32), Vec2(18, 40 - math.sqrt(39)), Vec2(23, 32)]
        curves = [{"type": "polyline", "points": points}]
        good, chord, bulge = [draw_rear(doc.modelspace(), curves, offset) for _ in range(3)]
        doc.entitydb[chord[0]].closed = True
        doc.entitydb[bulge[0]][0] = (*(points[0] + offset), 0, 0, 0.5)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "intersection.dxf"
            doc.saveas(path)
            saved = ezdxf.readfile(path)
        verify_rear(saved, good, curves, offset)
        for name, handles in (("chord", chord), ("bulge", bulge)):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "后方"):
                verify_rear(saved, handles, curves, offset)

    def test_half_angle_and_polyline_extreme_after_save(self):
        doc = ezdxf.new("R2018")
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 0}, 1, True)
        model = doc.modelspace()
        first = model.add_line((55, 90), (75, 90))
        other = model.add_line((55, 90), (75, 90 + 20 * math.tan(math.radians(45.005))))
        spec = {
            "kind": "angular",
            "edge_a": first.dxf.handle,
            "edge_b": other.dxf.handle,
            "paper_at_mm": [80, 100],
        }
        spec["dimension_handle"] = create(doc, spec, 1).dxf.handle
        poly = model.add_lwpolyline([(70, 70), (80, 55), (90, 60)])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "corner.dxf"
            doc.saveas(path)
            check = ezdxf.readfile(path)
        verify(check, spec)
        self.assertEqual(spec["displayed"], ["45.01°"])
        edge = check.entitydb[poly.dxf.handle]
        self.assertEqual(tuple(witness(edge, "vertex:1")), (80, 55))
        with self.assertRaises(ValueError):
            witness(edge, "vertex:-1")


def flange(perturb=0, square=False):
    base = box(80, 80, 8, (-40, -40, 0)) if square else cylinder(0, 0, 0, 40, 8)
    base = cut(base, cylinder(0, 0, -1, 9, 12))
    for i in range(4):
        angle = math.radians(45 + i * 90 + (perturb if i == 0 else 0))
        base = cut(base, cylinder(30 * math.cos(angle), 30 * math.sin(angle), -1, 3, 12))
    return base


def block():
    body = cut(box(110, 66, 30), box(29, 70, 15, (82, -2, 19)))
    body = fuse(body, cylinder(36, 33, 30, 14, 8))
    body = cut(body, cylinder(36, 33, -1, 6, 42))
    return cut(body, box(36, 24, 7, (18, 21, -1)))


class MachinedFeatures(unittest.TestCase):
    def draw(self, body, mode="quote", front=(0, 0, 1)):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = Path(tmp.name)
        source = p / "source.stp"
        save(body, source)
        out = p / "test"
        out.mkdir()
        orientation = {"front": front, "right": (1, 0, 0)} if front is not None else {}
        self.review = auto_job({"source": source, "mode": mode, **orientation}, out)
        self.report = read(out / "review.json")
        self.items = read(out / "dimensions.json")["items"]
        self.extra = []
        if self.review["supplement_dimension_count"]:
            self.extra = read(out / "supplement_dimensions.json")["items"]
            self.supplement = ezdxf.readfile(out / "supplement.dxf")
            self.assertFalse(self.supplement.audit().has_errors)
            self.assertEqual(len(self.extra), len(self.supplement.modelspace().query("DIMENSION")))
            self.assertTrue(all(i["points_verified"] for i in self.extra))
        self.file = ezdxf.readfile(out / "sheet.dxf")
        self.assertFalse(self.file.audit().has_errors)
        self.assertTrue(all(i["points_verified"] for i in self.items))
        self.features = {d["feature"]: d["displayed"][0] for d in self.items}
        self.labels = list(self.features.values())

    def test_flange(self):
        self.draw(flange())
        self.assertEqual(self.labels.count("Ø80.00"), 1, self.features)
        self.assertNotIn("80.00", self.labels)
        self.assertNotIn("40.00", self.labels)
        # At 1:2 the central cut is too close to either bolt row for shared arrows.
        # Its unique diameter must use the two walls of the actual central through bore.
        [bore] = [i for i in self.items + self.extra if i["displayed"] == ["Ø18.00"]]
        page, doc = self.report, self.file
        if bore in self.extra:
            page, doc = self.report["supplement"], self.supplement
        verify(doc, bore)
        self.assertTrue(bore["true_diameter"])
        self.assertAlmostEqual(bore["measured_mm"], 18)
        [section] = [s for s in page["sections"] if bore["view"] == "section_" + s["id"].split("-")[0]]
        [hole] = [b for b in section["bores"] if b["hole"] == bore["witness_id"]]
        [part] = hole["parts"]
        self.assertEqual(part["cylinder_face"], bore["cylinder_face"])
        self.assertCountEqual(part["walls"], (bore["edge_a"], bore["edge_b"]))
        self.assertAlmostEqual(part["diameter_mm"], 18)
        for (x, y, z), height in zip(sorted(part["ends_3d"], key=lambda pt: pt[2]), (0, 8), strict=True):
            self.assertAlmostEqual(math.hypot(x, y), 0)
            self.assertAlmostEqual(z, height)
        self.assertIn("4×Ø6.00 EQS", self.labels)
        self.assertIn("Ø60.00", self.labels)
        self.assertIn("45.00°", self.labels)
        pcd = next(i for i in self.items if i["feature"].endswith("孔组分布圆"))
        member = self.file.entitydb[pcd["bolt_circle"]["members"][-1]]
        member.dxf.center += (0.02, 0, 0)
        with self.assertRaisesRegex(ValueError, "孔心偏离"):
            verify(self.file, pcd)

    def test_irregular_pattern(self):
        self.draw(flange(1))
        self.assertNotIn("Ø60.00", self.labels)
        self.assertTrue(any("定位" in key for key in self.features))

    def test_square_plate_is_not_a_round_envelope(self):
        self.draw(flange(square=True))
        self.assertNotIn("Ø80.00", self.labels)
        self.assertEqual(self.labels.count("80.00"), 2)

    def test_boss_and_step(self):
        self.draw(block(), "professional")
        for expected in ("Ø28.00", "8.00", "28.00", "11.00", "110.00", "66.00", "38.00"):
            self.assertIn(expected, self.labels, self.features)
        pocket = [
            (i["feature"].split()[-1], i["displayed"][0])
            for i in self.items + self.extra
            if i["feature"].startswith("pockets/")
        ]
        self.assertCountEqual(pocket, [("腔长", "36.00"), ("腔宽", "24.00"), ("腔深", "6.00")])
        self.assertEqual(self.review["unplaced_count"], 0)
        self.assertEqual(self.review["supplement_section_count"], 1)

    @staticmethod
    def twin_bosses(diameter_delta=0, height_delta=0, drilled=False):
        body = box(92, 64, 12)
        for y, d, h in ((14, 16, 7), (46, 16 + diameter_delta, 7 + height_delta)):
            body = fuse(body, cylinder(36, y, 12, d / 2, h))
            if drilled:
                body = cut(body, cylinder(36, y, -1, 3, 22))
        return body

    def test_coincident_boss_profiles_keep_two_independent_end_circles(self):
        for drilled in (False, True):
            with self.subTest(drilled=drilled):
                self.draw(self.twin_bosses(drilled=drilled), "professional")
                group = [d for d in self.items if "凸台" in d["feature"]]
                self.assertCountEqual([d["displayed"][0] for d in group], ["2×Ø16.00", "2×7.00"])
                for dim in group:
                    verify(self.file, dim)
                    a, b = dim["boss_witnesses"]
                    self.assertEqual(dim["sources"], ["bosses/0", "bosses/1"])
                    self.assertTrue(set(a["cylinder_faces"]).isdisjoint(b["cylinder_faces"]))
                    self.assertNotEqual(a["end_circle"], b["end_circle"])
                    self.assertAlmostEqual(math.dist(a["tip_3d"], b["tip_3d"]), 32)
                    for w in (a, b):
                        self.assertEqual(len(w["end_faces"]), 2)
                        self.assertAlmostEqual(math.dist(w["base_3d"], w["tip_3d"]), 7)
                        self.assertAlmostEqual(w["diameter_mm"], 16)
                        for axis in "XY":
                            self.assertTrue(any(w["location_source"] in item["sources"]
                                                and item["feature"].endswith("定位" + axis) for item in self.items))
                with self.assertRaises(ValueError):
                    verify(self.file, {**dim, "boss_witnesses": [a, a]})
                self.file.entitydb[b["end_circle"]].dxf.radius += 0.001
                for dim in group:
                    with self.assertRaises(ValueError):
                        verify(self.file, dim)

    def test_boss_straight_band_excludes_a_conical_transition(self):
        body = box(92, 64, 12)
        for y in (14, 46):
            body = fuse(body, cylinder(36, y, 12, 8, 7))
            axis = gp_Ax2(gp_Pnt(36, y, 19), gp_Dir(0, 0, 1))
            body = fuse(body, BRepPrimAPI_MakeCone(axis, 8, 6, 2).Shape())
            body = fuse(body, cylinder(36, y, 21, 6, 4))
        self.draw(body, "professional")
        length, = [i for i in self.items if i["feature"].endswith("凸台柱段长度")]
        self.assertEqual(length["displayed"], ["2×4.00"])
        self.assertFalse(any(f.endswith("凸台高度") for f in self.features))
        for w in length["boss_witnesses"]:
            self.assertEqual([end[0]["type"] for end in w["end_faces"]], ["Cone", "Plane"])
            self.assertTrue(any(g.startswith(w["feature"] + " ") and "总高需复核" in g
                                for g in self.report["coverage_gaps"]))

    def test_equal_display_and_missing_faces_do_not_count_as_repeated_bosses(self):
        for dd, dh in ((0.002, 0), (0, 0.002)):
            with self.subTest(diameter_delta=dd, height_delta=dh):
                self.draw(self.twin_bosses(dd, dh), "professional")
                dims = [d for d in self.items if "凸台" in d["feature"]]
                self.assertCountEqual([d["displayed"][0] for d in dims], ["Ø16.00", "7.00"] * 2)
                self.assertTrue(all(len(d["sources"]) == 1 for d in dims))
                self.assertEqual(len({d["edge_a"] for d in dims}), 2)

        def wrong_band(*args):
            hints = advise(*args)
            rows = [r for r in hints["quiddity"]["data"]["records"] if r["family"] == "bosses"]
            rows[1]["faces"] = rows[0]["faces"]
            return hints

        with patch("automatic.advise", wrong_band):
            self.draw(self.twin_bosses(), "professional")
        dims = [d for d in self.items if "凸台" in d["feature"]]
        self.assertEqual([d["sources"] for d in dims], [["bosses/0"], ["bosses/0"]])
        self.assertTrue(any(g.startswith("bosses/1 ") for g in self.report["coverage_gaps"]))

    def test_pocket_cuts_prove_blind_and_intersecting_side_bores(self):
        body = cut(box(120, 80, 40), cylinder(42, 40, -1, 8, 55))
        for x in (14, 72):
            for y in (14, 66):
                body = cut(body, cylinder(x, y, -1, 3.3, 45))
                body = cut(body, cylinder(x, y, 34, 5.5, 8))
        body = cut(body, cylinder(42, -1, 18, 5, 43, (0, 1, 0)))
        body = cut(body, cylinder(-1, 40, 18, 6, 26, (1, 0, 0)))
        self.draw(cut(body, box(40, 32, 9, (22, 24, -1))), "professional")
        self.assertFalse(self.review["unsectioned_holes"])
        self.assertEqual(self.review["sectioned_hole_count"], 7)
        self.assertFalse(any("需补剖视" in g for g in self.review["coverage_gaps"]))
        reasons = set(self.report["hidden_lines"]["omitted"].values())
        for label, simple in (("Ø12.00 ↧ 25.00", True), ("Ø10.00", False)):
            dim = next(d for d in self.extra if d["displayed"] == [label])
            sec = next(s for s in self.report["supplement"]["sections"] if s["id"][0] == dim["view"][-1])
            bore, = [b for b in sec["bores"] if b["hole"] == dim["sources"][0]]
            self.assertEqual(bore["simple"], simple)
            self.assertEqual(sec["id"] + "/" + bore["hole"] in reasons, simple)
            part, = bore["parts"]
            self.assertEqual(dim["cylinder_face"], part["cylinder_face"])
            self.assertEqual(sec["kind"], "section_view")
            self.assertTrue(sec["rear_visible"])
            verify_walls(self.supplement, sec)
            if not simple:
                # Ø10 enters along Y and meets the Ø16 cross bore. The far rim
                # is a curve, not a line joining the two cut walls at Y=32.
                offset = Vec2(sec["offset_mm"])

                def zy(point):
                    p = Vec2(point) - offset
                    return Vec2(*(sec["origin_3d"][i] + p.x * sec["screen_right"][i]
                                  + p.y * sec["screen_up"][i] for i in (2, 1)))

                rear = [self.supplement.entitydb[h] for h in sec["rear_visible"]]
                lines = [(zy(e.dxf.start), zy(e.dxf.end)) for e in rear if e.dxftype() == "LINE"]
                self.assertFalse(uncovered(Vec2(13, 0), Vec2(23, 0), lines))
                self.assertTrue(uncovered(Vec2(13, 32), Vec2(23, 32), lines))
                curves = [[zy(p) for p in e.vertices()] for e in rear if e.dxftype() == "LWPOLYLINE"]
                arc, = [pts for pts in curves if abs(pts[0].y - 32) < 1e-6 and abs(pts[-1].y - 32) < 1e-6]
                self.assertAlmostEqual(abs(arc[0].x - arc[-1].x), 10)
                self.assertAlmostEqual(max(v.y for v in arc), 40 - math.sqrt(8**2 - 5**2), places=5)
            edge = self.supplement.entitydb[part["walls"][0]]
            original = edge.dxf.end
            edge.dxf.end = original + (0.1, 0, 0)
            with self.assertRaisesRegex(ValueError, "断面两侧孔壁或孔深"):
                verify_walls(self.supplement, sec)
            edge.dxf.end = original

    def test_retained_projection_excludes_loose_step_edges(self):
        from OCP.BRep import BRep_Builder
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeVertex
        from OCP.STEPControl import STEPControl_Reader
        from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SOLID
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS_Compound
        from project_step import digest, project_views, projected_curves, read_step, shapes, view_directions
        from section_visibility import retained_edges

        builder, part = BRep_Builder(), TopoDS_Compound()
        builder.MakeCompound(part)
        builder.Add(part, cut(box(30, 20, 10), cylinder(15, 10, -1, 3, 12)))
        # Behind the plane, above the part. This curve has no supporting face.
        builder.Add(part, BRepBuilderAPI_MakeEdge(gp_Pnt(15, 18, 12), gp_Pnt(15, 18, 19)).Edge())
        builder.Add(part, BRepBuilderAPI_MakeVertex(gp_Pnt(80, 60, 50)).Vertex())
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "wire.step"
            save(part, path)
            sha = digest(path)
            reader = STEPControl_Reader()
            reader.ReadFile(str(path))
            reader.TransferRoots()
            raw = reader.OneShape()
            self.assertTrue(TopExp_Explorer(raw, TopAbs_EDGE, TopAbs_FACE).More())
            solid, = shapes(raw, TopAbs_SOLID)
            shape, _, bodies = read_step(path)
            dirs = view_directions((0, -1, 0), (1, 0, 0))
            expected = {d: projected_curves(solid, *d) for d in dirs.values()}
            for workers in (0, 2):
                with self.subTest(workers=workers):
                    self.assertEqual(project_views(path, sha, shape, dirs, {}, workers), expected)
            plane = SimpleNamespace(origin=Vec3(0, 10, 0), x=Vec3(1, 0, 0), y=Vec3(0, 0, 1))
            self.assertCountEqual(retained_edges(shape, plane, 128), retained_edges(solid, plane, 128))
            self.assertEqual(digest(path), sha)
            self.assertEqual(bodies[0]["supplementary_geometry"], {
                "independent_edges": 1, "isolated_vertices": 1, "extra_faces": 0, "solid_only": True,
            })

        self.draw(part, "professional")
        self.assertEqual(self.report["supplementary_geometry"], bodies[0]["supplementary_geometry"])
        self.assertTrue(any("独立边" in line for line in self.report["coverage_gaps"]))
        spans = [i["displayed"][0] for i in self.items if i["feature"].startswith("外形 ")]
        self.assertCountEqual(spans, ["30.00", "20.00", "10.00"])

    def test_step_with_extra_face_or_second_body_is_not_reduced(self):
        from OCP.BRep import BRep_Builder
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopoDS import TopoDS_Compound
        from project_step import read_step, shapes

        other = box(3, 4, 5, (40, 0, 0))
        for extra, count, faces in ((shapes(other, TopAbs_FACE)[0], 1, 7), (other, 2, 12)):
            builder, part = BRep_Builder(), TopoDS_Compound()
            builder.MakeCompound(part)
            builder.Add(part, box(30, 20, 10))
            builder.Add(part, extra)
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "compound.step"
                save(part, path)
                shape, _, bodies = read_step(path)
            self.assertEqual(len(bodies), count)
            self.assertEqual(len(shapes(shape, TopAbs_FACE)), faces)
            if count == 1:
                self.assertFalse(bodies[0]["supplementary_geometry"]["solid_only"])
            else:
                self.assertNotIn("supplementary_geometry", bodies[0])

    def test_reversing_view_removes_slot_back_wall(self):
        from cut_regions import plane_regions
        from section_choice import Cut, cut_lines
        from section_visibility import rear_curves
        from sections import prepare_cut

        shape = cut(box(30, 20, 10), box(6, 15, 12, (12, -1, -1)))
        for sign in (1, -1):
            o, x, y = Vec3(0, 10, 0), Vec3(sign, 0, 0), Vec3(0, 0, 1)
            loops = plane_regions(shape, o, x, y, 128)
            self.assertEqual(len(loops), 2)
            plane = Cut(SimpleNamespace(scale=1), o, x, y, loops)
            prepare_cut(shape, plane, 128)
            rear = list(rear_curves(plane, cut_lines(loops)))
            if sign < 0:
                self.assertEqual(rear, [])  # The bridge lies entirely in the removed half.
            else:
                for z in (0, 10):
                    self.assertFalse(uncovered(Vec2(12, z), Vec2(18, z), [c["points"] for c in rear]))

    def test_failed_section_projection_is_not_a_removed_section(self):
        plate = cut(box(60, 36, 12), cylinder(14, 8, -1, 3, 14))
        for failure in (RuntimeError("HLR"), ValueError("invalid solid"), []):
            with self.subTest(failure=failure), patch("section_visibility.projected_curves") as project:
                if isinstance(failure, Exception):
                    project.side_effect = failure
                else:
                    project.return_value = {"visible": failure}
                with self.assertRaisesRegex(ValueError, "剖切后"):
                    self.draw(plate, "professional")

    def test_lost_rear_edge_is_not_accepted(self):
        from sections import draw_rear

        def incomplete(*args):
            return draw_rear(*args)[:-1]

        plate = cut(box(60, 36, 12), cylinder(14, 8, -1, 3, 14))
        with patch("sections.draw_rear", side_effect=incomplete), self.assertRaisesRegex(ValueError, "后方"):
            self.draw(plate, "professional")

    def test_fractional_bore_and_oblique_chamfer(self):
        plate = chamfered_plate(80, 60, 12, 4, 4, 7 / 4)
        self.draw(cut(plate, cylinder(30, 26, -1, 12.7 / 3, 14)))
        self.assertIn("4×29.74°", self.labels)
        self.assertIn("4×4.00", self.labels)
        bore = next(i for i in self.items if i["displayed"] == ["Ø8.47"])
        self.assertAlmostEqual(bore["measured_mm"], 25.4 / 3, places=7)

    def test_fractional_boss_step_and_slot(self):
        u = 25.4 / 3
        shape = cut(box(120, 80, 30), box(4 * u + 2, 82, u + 2, (120 - 4 * u, -1, 30 - u)))
        shape = fuse(shape, cylinder(35, 40, 30, u, u))
        shape = cut(shape, cylinder(35, 40, -1, u / 2, 45))
        shape = cut(shape, box(4 * u, 2 * u, u + 1, (20, 25, -1)))
        slot = box(u, 2 * u, 30, (102 - u / 2, 30, -1))
        for y in (30, 30 + 2 * u):
            slot = fuse(slot, cylinder(102, y, -1, u / 2, 30))
        shape = cut(shape, slot)
        self.draw(shape, "professional", front=None)
        dims = {d["feature"]: d for d in self.items + self.extra}
        self.assertEqual(self.report["view_choice"]["method"], "verified boss end")
        self.assertFalse(self.report["unplaced_count"])
        for feature, value, label in (
            ("bosses/0 凸台直径", 2 * u, "Ø16.93"), ("bosses/0 凸台高度", u, "8.47"),
            ("through_steps/0 台阶Y", 4 * u, "33.87"), ("through_steps/0 台阶X", u, "8.47"),
            ("slots/0 槽长", 3 * u, "25.40"), ("slots/0 槽宽", u, "8.47"),
        ):
            with self.subTest(feature=feature):
                self.assertIn(feature, dims, self.features)
                dim = dims[feature]
                self.assertAlmostEqual(dim["measured_mm"], value)
                self.assertEqual(dim["displayed"], [label])
                verify(self.file if dim in self.items else self.supplement, dim)
        # This bore really opens into the underside recess at the cutting plane.
        proof = dims["holes/0 孔径"]["through_wall_check"]
        self.assertAlmostEqual(proof["axial_span_mm"], 30)
        self.assertEqual(proof["depth_hint_mm"], 38.47)
        self.assertFalse(proof["dimensioned_depth"])

        def inconsistent(*args):
            tools = advise(*args)
            for row in tools["quiddity"]["data"]["records"]:
                p = row["parameters"]
                if row["family"] == "bosses":
                    p["height"] += 0.02
                elif row["family"] == "through_steps":
                    p["section"][1][0] += 0.002
                elif row["family"] == "slots":
                    row["faces"] = row["faces"][:1]
            return tools

        with patch("automatic.advise", side_effect=inconsistent):
            self.draw(shape, "professional")
        self.assertEqual(self.report["view_choice"]["method"], "specified")
        for family in ("bosses", "through_steps", "slots"):
            self.assertFalse(any(d["feature"].startswith(family) for d in self.items + self.extra))
            self.assertTrue(any(g.startswith(family) for g in self.report["coverage_gaps"]))

    def test_fractional_local_bore_and_counterbore_depth(self):
        unit = 25.4 / 3
        down = (0, 0, -1)
        blind = cut(box(100, 80, 30), cylinder(75, 40, 30, 5, unit * 2, down))
        # Force the local route, leaving the actual clipping and proof untouched.
        with patch("section_choice.plane_regions", return_value=[]):
            self.draw(blind, "professional")
        local, = self.report["local_sections"]
        self.assertFalse(self.report["supplement"])
        self.assertEqual(self.features["holes/0 孔径"], "Ø10.00 ↧ 16.93")
        verify_walls(self.file, local)
        part, = local["bores"][0]["parts"]
        self.assertAlmostEqual(math.dist(*part["ends_3d"]), unit * 2)
        self.assertAlmostEqual(local["material_area_mm2"],
                               (10 + 5.2 / local["scale"]) * (unit * 2 + 2.7 / local["scale"]) - 10 * unit * 2)
        plate = cut(box(100, 80, 30), cylinder(30, 62, -1, 4, 32))
        self.draw(cut(plate, cylinder(30, 62, 30, unit, unit, down)), "professional")
        self.assertFalse(any("跨度" in g for g in self.report["coverage_gaps"]))
        self.assertIn("⌴Ø16.93 ↧ 8.47", self.labels)
        bore, = self.report["sections"][0]["bores"]
        self.assertTrue(bore["simple"])
        self.assertEqual(len(bore["parts"]), 2)
        for part, depth in zip(bore["parts"], (unit, 30 - unit), strict=True):
            self.assertAlmostEqual(math.dist(*part["ends_3d"]), depth)
            self.assertEqual(part["depth_hint_mm"], round(depth, 2))

    def test_equal_rounded_depth_at_a_crossing_keeps_both_tangents(self):
        # Both side holes have the very same maximum span and the hint 12.80.
        # Only the uninterrupted wall has two complete circular ends.
        depth = 18 - math.sqrt(27)
        cross = cut(box(60, 36, 20), cylinder(30, 18, -1, 6, 22))
        tool = cylinder(30, -1, 10, 3, 19, (0, 1, 0))
        for cut_through, block in ((True, cross), (False, box(60, depth, 20))):
            with self.subTest(intersecting=cut_through):
                self.draw(cut(block, tool), "professional", front=None)
                hole, = [i for i in self.items if i["displayed"] == ["Ø6.00"]]
                name = hole["witness_id"]
                section, = [s for s in self.report["sections"] if s["id"][0] == hole["view"][-1]]
                verify_walls(self.file, section)
                bore, = [b for b in section["bores"] if b["hole"] == name]
                self.assertEqual(bore["simple"], not cut_through)
                self.assertAlmostEqual(math.dist(*bore["parts"][0]["ends_3d"]), depth)
                self.assertEqual(any("实际轴向跨度" in g for g in self.report["coverage_gaps"]), cut_through)
                lines = [e for e in self.file.modelspace().query("LINE")
                         if e.dxf.layer in ("HIDDEN", "HIDDEN_REF")
                         and abs(e.dxf.start.distance(e.dxf.end) - depth) < 1e-6]
                omitted = self.report["hidden_lines"]["omitted"]
                if cut_through:
                    self.assertEqual(hole["through_wall_check"]["depth_hint_mm"], 12.80)
                    self.assertEqual(len(lines), 2)
                    self.assertTrue(all(e.dxf.layer == "HIDDEN" and e.dxf.handle not in omitted for e in lines))
                    self.assertAlmostEqual(lines[0].dxf.start.distance(lines[1].dxf.start), 6)
                else:
                    self.assertNotIn("through_wall_check", hole)
                    self.assertEqual(bore["parts"][0]["depth_hint_mm"], 12.80)
                    self.assertTrue(any(e.dxf.layer == "HIDDEN_REF" and
                                        omitted.get(e.dxf.handle) == section["id"] + "/" + name for e in lines))

    @staticmethod
    def two_slots(shift=0, width_delta=0):
        u = 25.4 / 3
        shape = box(92, 56, u)
        for y, start, width in ((13, 27, u), (38, 27 + shift, u + width_delta)):
            tool = box(2 * u, width, u + 2, (start, y - width / 2, -1))
            for x in (start, start + 2 * u):
                tool = fuse(tool, cylinder(x, y, -1, width / 2, u + 2))
            shape = cut(shape, tool)
        return shape

    def test_fractional_slot_walls_in_both_sections(self):
        u = 25.4 / 3
        self.draw(self.two_slots(), "professional", front=None)
        self.assertIn("2×25.40", self.labels)
        self.assertIn("2×8.47", self.labels)
        self.assertEqual(len(self.report["sections"]), 2)
        for sec in self.report["sections"]:
            verify_walls(self.file, sec)
            slot, = sec["slots"]
            self.assertAlmostEqual(slot["width_mm"], u)
            self.assertAlmostEqual(slot["span_mm"], 3 * u)
            self.assertAlmostEqual(math.dist(*slot["ends_3d"]), u)

    def test_slot_groups_compare_actual_endpoints_and_widths(self):
        for shift, width, copies in ((1.67e-7, 0, 2), (2e-6, 0, 1), (0, 2e-6, 1)):
            with self.subTest(shift=shift, width=width):
                self.draw(self.two_slots(shift, width), "professional", front=None)
                for label in ("槽长", "槽宽"):
                    dims = [d for d in self.items + self.extra if d["feature"].endswith(label)]
                    self.assertEqual(len(dims), 2 // copies)
                    self.assertEqual({s for d in dims for s in d["sources"]}, {"slots/0", "slots/1"})
                    for d in dims:
                        self.assertEqual(d.get("count", 1), copies)
                        self.assertEqual(len(d.get("copies", [])), copies - 1)
                        verify(self.file if d in self.items else self.supplement, d)

    def test_fractional_pocket_with_and_without_bores(self):
        u = 25.4 / 3
        block = cut(box(100, 80, 30), box(4 * u, 2 * u, u + 1, (15, 20, -1)))
        down = (0, 0, -1)
        drilled = cut(block, cylinder(75, 40, 30, 5, 2 * u, down))
        drilled = cut(drilled, cylinder(30, 62, -1, 4, 32))
        drilled = cut(drilled, cylinder(30, 62, 30, u, u, down))
        for case, shape in (("drilled", drilled), ("plain", block), ("rotated", rotate(block))):
            with self.subTest(case=case):
                self.draw(shape, "professional", front=None)
                dims = {d["feature"]: d for d in self.items + self.extra}
                self.assertEqual(self.review["supplement_section_count"], 2)
                self.assertEqual(self.report["supplement"]["print_scale"], 1)
                for name, value, label in (
                    ("长", 4 * u, "33.87"), ("宽", 2 * u, "16.93"), ("深", u, "8.47"),
                ):
                    dim = dims["pockets/0 腔" + name]
                    self.assertAlmostEqual(dim["measured_mm"], value)
                    self.assertEqual(dim["displayed"], [label])
                    verify(self.file if dim in self.items else self.supplement, dim)
                for name, value in (("长", 15), ("宽", 20)):
                    self.assertAlmostEqual(dims["pockets/0 腔" + name + "方向定位"]["measured_mm"], value)
                self.assertFalse(any(g.startswith(("pockets/", "section_recesses/")) or "跨度" in g
                                     for g in self.report["coverage_gaps"]))
                if case == "drilled":
                    local, = self.report["local_sections"]
                    verify_walls(self.file, local)
                    self.assertEqual(self.features["holes/0 孔径"], "Ø10.00 ↧ 16.93")
                    self.assertFalse(self.report["unsectioned_holes"])

    def test_open_recess_proves_only_across_the_two_named_walls(self):
        u = 25.4 / 3
        stock = cut(box(100, 80, 26), box(20, 82, 12, (81, -1, -1)))
        shape = cut(stock, box(102, 2 * u, u + 1, (-1, 30 - u, -1)))
        self.draw(shape, "professional")
        dims = {d["feature"]: d for d in self.items + self.extra}
        self.assertNotIn("pockets/0 腔长", dims)
        for label, value, text in (("宽", 2 * u, "16.93"), ("深", u, "8.47"), ("宽方向定位", 30 - u, "21.53")):
            d = dims["pockets/0 腔" + label]
            self.assertAlmostEqual(d["measured_mm"], value)
            self.assertEqual(d["displayed"], [text])
            verify(self.file if d in self.items else self.supplement, d)
        self.assertTrue(any(g.startswith("pockets/0 ") for g in self.report["coverage_gaps"]))

        def missing_wall(*args):
            hints = advise(*args)
            row = next(r for r in hints["quiddity"]["data"]["records"] if r["id"] == "pockets/0")
            row["faces"][1] = row["faces"][0]
            return hints

        with patch("automatic.advise", missing_wall):
            self.draw(shape, "professional")
        self.assertFalse(any(d["feature"].startswith("pockets/") for d in self.items + self.extra))

    def test_hidden_bore_axes_without_a_pocket_or_after_a_rejected_page(self):
        # The bores under the overhangs have no visible circular entrance.
        # Repeat with six narrow channels that overfill the first section.
        body = cut(box(100, 80, 12), box(12, 82, 11, (89, -1, 2)))
        for y, width in ((6, 14), (74, 13)):
            body = cut(body, box(88, width, 3, (-1, y - 7, 4)))
            for x in (12, 78):
                body = cut(body, cylinder(x, y, -1, 1.6256, 6))
        for count in (0, 6):
            with self.subTest(channels=count):
                for i in range(count):
                    body = cut(body, box(102, 7.2 + i * 0.05, 7.35, (-1, 16 + i * 8.5344, 5.65)))
                self.draw(body, "professional")
                self.assertEqual(self.report["unsectioned_holes"], [])
                self.assertEqual(self.report["supplement_dimension_count"], 4)
                sections = self.report["supplement"]["sections"]
                self.assertEqual([s["id"] for s in sections], ["A-A", "B-B"])
                for sec in sections:
                    verify_walls(self.supplement, sec)
                holes = {f"holes/{i}" for i in range(4)}
                self.assertEqual({b["hole"] for s in sections for b in s["bores"]}, holes)
                self.assertEqual({d["feature"] for d in self.extra}, {name + " 孔径" for name in holes})
                for d in self.extra:
                    verify(self.supplement, d)
                    self.assertEqual(d["displayed"], ["Ø3.25"])
                    self.assertIn(d["sources"][0] + " 断面已核孔径，孔口和孔轴定位需复核", self.report["coverage_gaps"])

    def test_opposite_counterbores(self):
        plate = box(100, 60, 16)
        for x, y, z in [(20, 15, -1), (75, 40, 11)]:
            plate = cut(cut(plate, cylinder(x, y, -1, 3, 18)), cylinder(x, y, z, 6, 6))
        self.draw(plate, "professional")
        seats = [i for i in self.items if i["feature"].endswith("沉孔直径")]
        self.assertEqual(len({i["view"] for i in seats}), 2)
        self.assertTrue(all(i.get("count", 1) == 1 and i["measured_mm"] == 12 for i in seats))

    def test_fractional_thread_uses_the_analytic_crest(self):
        crest = 25.4 * 5 / 6
        shape = threaded_flange(True, crest=crest)

        hint = crest - 0.000015

        def sampled(*args):
            tools = advise(*args)
            row, = [r for r in tools["quiddity"]["data"]["records"] if r["family"] == "modelled_threads"]
            row["parameters"]["major_diameter"] = 2 * hint
            return tools

        with patch("automatic.advise", side_effect=sampled):
            self.draw(shape, "professional", front=None)
        thread, = self.report["thread_conventions"]
        self.assertAlmostEqual(thread["crest_radius_mm"], crest)
        self.assertAlmostEqual(thread["crest_radius_hint_mm"], hint)
        self.assertTrue(self.report["thread_marks"])
        verify_threads(self.file, self.report["thread_marks"])
        self.assertAlmostEqual(self.report["section"]["material_area_mm2"],
                               60 * 6 + 46 * 15 + 2 * crest * 13 - 16 * 30 - 22 * 4)

    def test_shorter_rulers_stay_inside_the_overall_height(self):
        self.draw(four_rows(), "professional")
        outer = next(i for i in self.items if i["feature"] == "外形 Y")
        offsets = [i for i in self.items if i["view"] == outer["view"] and i["feature"].endswith("定位Y")]
        self.assertEqual(len(offsets), 4)
        self.assertEqual(outer["view"], "left")
        bound = outer["paper_at_mm"][0]
        for item in offsets:
            pos = item["paper_at_mm"][0]
            self.assertLess((pos - bound) * (bound - 321), 0)


if __name__ == "__main__":
    unittest.main()
