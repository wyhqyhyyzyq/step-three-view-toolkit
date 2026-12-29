"""Reproductions of toolkit acceptance findings. No customer models needed."""

import hashlib
import math
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import ezdxf
import configure
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.gp import gp_Ax2, gp_Dir, gp_Elips
from test_models import (
    BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepPrimAPI_MakePrism,
    box, cut, cylinder, fuse, gp_Pnt, gp_Vec, save,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "engine"))

from annotation import create, support, verify
from job import draw_frame, read, sheet_layout
from selection import Selection, View, alternatives
from automatic import auto_job, place_dimensions
from placement import Layout
import automatic
import project_step
from hlr_curves import edge_item


class FileChecks(unittest.TestCase):
    def test_perpendicular_bores_can_follow_an_oblique_one(self):
        oblique = (math.sqrt(0.5), math.sqrt(0.5), 0)
        axes = [oblique, (1, 0, 0), (0, 1, 0)]
        self.assertFalse(automatic.perpendicular_bores(axes[:2]))
        self.assertTrue(automatic.perpendicular_bores(axes))

    def test_autocad_entry_points_load_outside_repository(self):
        folder = ROOT / ".agents/skills/autocad-automation/scripts"
        for name in ("acad_preflight", "acad_dotnet_preflight", "acad_dotnet_regression"):
            with self.subTest(name=name), TemporaryDirectory() as temp:
                proc = subprocess.run(
                    [sys.executable, "-I", "-B", folder / (name + ".py"), "--help"],
                    cwd=temp, capture_output=True, timeout=20,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))

    def test_requirements_with_comments_and_ranges(self):
        with TemporaryDirectory() as temp:
            req = Path(temp) / "requirements.txt"
            for content, status in [("# deps\n\nezdxf>=1.4  # DXF\n", 0), ("ezdxf>=8000", 1)]:
                req.write_text(content, encoding="utf-8")
                proc = subprocess.run([sys.executable, HERE / "check_requirements.py", req])
                self.assertEqual(proc.returncode, status)

    def test_relative_requirements_and_cycles(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            nested = root / "local files"
            nested.mkdir()
            req, middle, leaf = root / "all.txt", nested / "cli.txt", root / "common.txt"
            req.write_text("-r local files/cli.txt  # relative\n-r common.txt", encoding="utf-8-sig")
            middle.write_text("--requirement ../common.txt", encoding="utf-8")
            for text, expected in [
                ('ezdxf>=1.4\nezDXF>9000; python_version < "2"', 0),
                ("ezdxf>9000", 1), ("-r all.txt", 1), ("-r missing.txt", 1),
            ]:
                leaf.write_text(text, encoding="utf-8")
                proc = subprocess.run([sys.executable, HERE / "check_requirements.py", req], capture_output=True)
                self.assertEqual((proc.returncode, proc.stderr), (expected, b""))

    def test_installed_requirements_and_mcp_configuration(self):
        for name in ("requirements-cli.txt", "requirements.txt"):
            with self.subTest(name=name):
                subprocess.run([sys.executable, HERE / "check_requirements.py", HERE / name], check=True)
        self.assertTrue(configure.can_import(sys.executable, []))

    def test_configure_rejects_stale_or_mixed_environments(self):
        # Override only distribution metadata. The real modules still import.
        for package, version in (("mcp", "1.27.2"), ("pydantic-settings", "2.14.1"),
                                 ("cadquery-ocp", "8.0.1.2.0"), ("cadquery-ocp-novtk", "7.7.0")):
            with self.subTest(package=package), TemporaryDirectory() as temp:
                info = Path(temp) / f"{package.replace('-', '_')}-{version}.dist-info"
                info.mkdir()
                (info / "METADATA").write_text(f"Name: {package}\nVersion: {version}\n", encoding="utf-8")
                with patch.dict(os.environ, PYTHONPATH=os.pathsep.join([temp, os.getenv("PYTHONPATH", "")])):
                    self.assertFalse(configure.can_import(sys.executable, []))
                    if package == "cadquery-ocp":
                        with self.assertRaisesRegex(ValueError, "避免混装两个内核"):
                            configure.can_import(sys.executable, [], reject_legacy=True)
                if package.startswith("cadquery-"):
                    self.assertFalse(configure.can_import(sys.executable, [temp]))

    def test_angle_round_trip(self):
        doc = ezdxf.new("R2018")
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        m = doc.modelspace()
        a = m.add_line((10, 10), (20, 10))
        for angle, label in [(45.005, "45.01°"), (45.0049, "45.00°"), (45.015, "45.02°")]:
            rad = math.radians(angle)
            b = m.add_line((10, 10), (10 + 10 * math.cos(rad), 10 + 10 * math.sin(rad)))
            spec = dict(kind="angular", edge_a=a.dxf.handle, edge_b=b.dxf.handle, paper_at_mm=[40, 23])
            spec["dimension_handle"] = create(doc, spec, 1).dxf.handle
            with self.subTest(angle=angle), TemporaryDirectory() as temp:
                dest = Path(temp) / "angle.dxf"
                doc.saveas(dest)
                verify(ezdxf.readfile(dest), spec)
                self.assertEqual(spec["displayed"], [label])
                self.assertAlmostEqual(spec["measured_deg"], angle, places=9)

    def test_inner_polyline_vertex_is_a_reopenable_witness(self):
        doc = ezdxf.new("R2018")
        e = doc.modelspace().add_lwpolyline([(0, 1), (2, 8), (6, 0)])
        meta = {"scale": 1, "view_origins_paper_mm": {"front": [0, 0]}}
        view = View(doc, {"visible": [{"dxf_handle": e.dxf.handle}]}, "front", meta)
        top = view.support_at(1, 8, 1)
        self.assertIsNotNone(top)
        spec = dict(kind="vertical", edge_a=e.dxf.handle, point_a="end", edge_b=top[0], point_b=top[1])
        self.assertEqual(support(doc, spec)[1], 8)
        e[1] = (2, 7)
        self.assertEqual(support(doc, spec)[1], 7)

    def test_degenerate_supplement(self):
        cut = SimpleNamespace(parent=SimpleNamespace(name="front", scale=1), height=0)
        with self.assertRaises(ValueError):
            sheet_layout({"front": [0, 0, 12, 30]}, True, True, False, [cut])

    def test_rotated_ellipse_extrema_are_on_curve(self):
        angle = math.radians(23)
        x, y = math.cos(angle), math.sin(angle)
        axes = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(x, y, 0))
        edge = BRepBuilderAPI_MakeEdge(gp_Elips(axes, 80, 14)).Edge()
        pts = edge_item(edge)["points"]
        for j, extent in enumerate((math.hypot(80*x, 14*y), math.hypot(80*y, 14*x))):
            self.assertAlmostEqual(max(p[j] for p in pts), extent, places=7)
            self.assertAlmostEqual(min(p[j] for p in pts), -extent, places=7)
        for a, b in pts:
            self.assertAlmostEqual(((a*x + b*y)/80)**2 + ((b*x - a*y)/14)**2, 1, places=9)

    def test_windows_keeps_parallel_hlr_for_unsimplified_threads(self):
        with patch.object(project_step.os, "name", "nt"), patch.object(project_step.os, "cpu_count", return_value=8):
            for faces, ordinary, threaded in ((79, 0, 0), (80, 0, 2), (99, 0, 2), (664, 0, 2), (665, 2, 2)):
                self.assertEqual(project_step.projection_workers(faces, False), ordinary)
                self.assertEqual(project_step.projection_workers(faces, True), threaded)
        with patch.object(project_step.os, "name", "posix"), patch.object(project_step.os, "cpu_count", return_value=2):
            self.assertEqual(project_step.projection_workers(80, False), 1)
        with patch.object(project_step.os, "cpu_count", return_value=1):
            self.assertEqual(project_step.projection_workers(99, True), 0)

    def test_parallel_projection_matches_serial_and_reuses_probe(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "body.step"
            save(cut(box(100, 60, 16), cylinder(17, 19, -1, 3, 20)), path)
            dirs = project_step.view_directions((0, 0, 1), (1, 0, 0))
            shape = project_step.read_step(path)[0]
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            expected = {d: project_step.projected_curves(shape, *d) for d in dirs.values()}
            for workers in (0, 2):
                cached = {dirs["top"]: expected[dirs["top"]]}
                actual = project_step.project_views(path, digest, shape, dirs, cached, workers)
                self.assertEqual(actual, expected)
                self.assertIs(actual[dirs["top"]], expected[dirs["top"]])
            with patch("project_step.ProcessPoolExecutor", side_effect=PermissionError):
                self.assertEqual(project_step.project_views(path, digest, shape, dirs, {}, 2), expected)
            with self.assertRaises(ValueError):
                project_step.project_file_view(path, "0" * 64, dirs["left"])

    def test_overlapping_bevels_do_not_inflate_quantity(self):
        doc = ezdxf.new("R2018")
        m = doc.modelspace()
        lines = [m.add_line((96, 60), (100, 56)), m.add_line((100, 56), (100, 0))]
        meta = {"scale": 1, "view_origins_paper_mm": {"front": [0, 0]}}
        view = View(doc, dict(visible=[{"dxf_handle": e.dxf.handle} for e in lines],
                              normal_toward_viewer=[0, 0, 1], screen_right=[1, 0, 0],
                              screen_up=[0, 1, 0]), "front", meta)
        sel = Selection(doc, {"front": view}, {})
        for i in (1, 5):
            params = dict(at=[98, 58, i], corner=[100, 60, i], axis="z", leg1=4, leg2=4, angle=45)
            self.assertTrue(sel.bevel(dict(parameters=params, id=f"chamfers/{i}")))
        self.assertEqual(len(sel.items), 1)
        self.assertEqual(sel.items[0].get("count", 1), 1)
        self.assertEqual(sel.items[0]["chamfer_edges"], [lines[0].dxf.handle])
        self.assertTrue(any("chamfers/5" in s and "重合" in s for s in sel.gaps))

    def test_coincident_opposite_blind_holes_need_independent_walls(self):
        doc = ezdxf.new("R2018")
        circle = doc.modelspace().add_circle((15, 30), 3)
        meta = {"scale": 1, "view_origins_paper_mm": {"front": [0, 0]}}
        view = View(doc, dict(visible=[{"dxf_handle": circle.dxf.handle}],
                              normal_toward_viewer=[0, 0, 1], screen_right=[1, 0, 0],
                              screen_up=[0, 1, 0]), "front", meta)
        sel = Selection(doc, {"front": view}, {})
        rows = []
        for i, (z, sign) in enumerate(((0, 1), (20, -1))):
            p = dict(axis=[0, 0, sign], location=[15, 30, z], diameter=6, depth=5, bottom="flat")
            rows.append(dict(family="holes", parameters=p, id=f"holes/{i}"))
        sel.holes(rows)
        self.assertFalse(sel.items)
        self.assertEqual(len(sel.located["front"]), 1)
        self.assertEqual([d["sources"] for d in sel.section_targets], [["holes/0"], ["holes/1"]])

    def test_fillet_groups_by_side_and_true_radius(self):
        doc = ezdxf.new("R2018")
        edges, features = [], []
        for i, (sweep, side) in enumerate([(90, "convex"), (50, "convex"), (90, "concave")]):
            arc = doc.modelspace().add_arc((i * 20, 0), 5, 0, sweep)
            edges.append({"dxf_handle": arc.dxf.handle})
            features.append(dict(family="fillets", id=f"fillets/{i}",
                                 parameters=dict(at=[i * 20 + 4, 0, 3], axis="y", radius=5, side=side)))
        meta = {"scale": 1, "view_origins_paper_mm": {"top": [0, 0]}}
        view = View(doc, dict(visible=edges, normal_toward_viewer=[0, -1, 0],
                             screen_right=[1, 0, 0], screen_up=[0, 0, 1]), "top", meta)
        sel = Selection(doc, {"top": view}, {})
        sel.fillets(features)
        self.assertFalse(sel.gaps)
        self.assertEqual([i["sources"] for i in sel.items], [["fillets/0", "fillets/1"], ["fillets/2"]])
        other, = alternatives(sel.items[0], sel.views)
        self.assertEqual(other["edge_a"], edges[1]["dxf_handle"])
        self.assertEqual(other["count"], 2)
        self.assertFalse(list(alternatives(sel.items[1], sel.views)))

    def test_envelope_reserves_space_in_fallback_view(self):
        doc = ezdxf.new("R2018")
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        views = {}
        for name, a, b in [("front", (28, 60), (406, 115)), ("left", (302, 168), (340, 223))]:
            line = doc.modelspace().add_line(a, b)
            meta = dict(scale=1, view_origins_paper_mm={name: [0, 0]})
            views[name] = View(doc, {"visible": [{"dxf_handle": line.dxf.handle}]}, name, meta)
        sel = Selection(doc, views, {})
        sel.overall(views["front"], 1, 1, "外形 Y")
        for i, length in enumerate([8, 12, 15, 18, 25, 30, 36, 42, 46, 50]):
            h = doc.modelspace().add_line((340, 168), (340, 168 + length)).dxf.handle
            sel.linear(views["left"], f"孔位 {i}", 1, (h, "start"), (h, "end"), 1)
        layout = Layout(doc, 1, {name: v.bounds for name, v in views.items()})
        items, _ = place_dimensions(sel, layout, {})
        self.assertEqual(items[0]["view"], "left")
        self.assertEqual(len(items), 11, sel.gaps)

    def test_envelope_stays_outside_nested_spans(self):
        doc = ezdxf.new("R2018")
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        bounds = (302, 168, 340, 223)
        view = SimpleNamespace(name="left", bounds=bounds)
        sel = Selection(doc, {"left": view}, {})
        for i, length in enumerate([55, 8, 12, 15, 18, 25, 30, 36, 42, 46, 50]):
            line = doc.modelspace().add_line((340, 168), (340, 168 + length))
            ref = line.dxf.handle
            sel.linear(view, f"孔位 {i}" if i else "外形 Y", 1, (ref, "start"), (ref, "end"), 1)
        items, _ = place_dimensions(sel, Layout(doc, 1, {"left": bounds}), {})
        self.assertEqual(len(items), 11)
        outer = next(i["paper_at_mm"][0] for i in items if i["feature"] == "外形 Y")
        for i in items:
            x = i["paper_at_mm"][0]
            if i["feature"] != "外形 Y" and (x > 340) == (outer > 340):
                self.assertLess(abs(x - 321), abs(outer - 321))


def clipped_plate(dx, dy, side=False):
    rim = BRepBuilderAPI_MakePolygon()
    height = 20 if side else 60
    for x, y in [(0, 0), (100, 0), (100, height - dy), (100 - dx, height), (0, height)]:
        rim.Add(gp_Pnt(x, 0, y) if side else gp_Pnt(x, y, 0))
    rim.Close()
    axis = gp_Vec(0, 60, 0) if side else gp_Vec(0, 0, 10)
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(rim.Wire()).Face(), axis).Shape()


def six_rows():
    part = cut(box(140, 120, 10), cylinder(30, 12, 4, 3, 8))
    for y, d in [(32, 5), (52, 7), (72, 9), (92, 11), (108, 8)]:
        part = cut(part, cylinder(30, y, -1, d / 2, 12))
    return part


def counterbored_pair(opposed=True):
    part = box(100, 60, 16)
    for x, y, z in ((20, 15, -1 if opposed else 11), (75, 40, 11)):
        part = cut(part, cylinder(x, y, -1, 3, 18))
        part = cut(part, cylinder(x, y, z, 6, 6))
    return part


class GeometryChecks(unittest.TestCase):
    def draw(self, body, mode="professional", **options):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        source = root / "part.step"
        save(body, source)
        stage = root / "result"
        stage.mkdir()
        auto_job({"source": source, "mode": mode, **options}, stage)
        self.report = read(stage / "review.json")
        self.dims = []
        for page in ("sheet", "supplement"):
            if (stage / (page + ".dxf")).exists():
                doc = ezdxf.readfile(stage / (page + ".dxf"))
                self.assertFalse(doc.audit().has_errors)
                name = "dimensions.json" if page == "sheet" else "supplement_dimensions.json"
                for spec in read(stage / name)["items"]:
                    verify(doc, spec)
                    self.dims.append(spec)
        return [d["displayed"][0] for d in self.dims]

    def test_fractional_bore_retains_real_diameter(self):
        hole = cylinder(25.123456, 20.654321, -1, 25.4 / 6, 14)
        labels = self.draw(cut(box(80, 50, 12), hole))
        self.assertIn("Ø8.47", labels)
        diameter = self.dims[labels.index("Ø8.47")]
        self.assertTrue(diameter["true_diameter"])
        self.assertAlmostEqual(diameter["measured_mm"], 25.4 / 3, places=7)

    def test_inconsistent_silhouette_uses_real_aligned_datum(self):
        # Inject the small excursion seen on approximated HLR silhouettes.
        project = project_step.projected_curves
        offsets = {(0, 0, 1): -0.0003}

        def shifted_front(shape, normal, right):
            result = project(shape, normal, right)
            if normal in offsets:
                for edge in result["visible"]:
                    if edge["type"] == "line" and min(x for x, y in edge["points"]) == 0:
                        edge["points"] = [(x if x else offsets[normal], y) for x, y in edge["points"]]
                        edge["type"] = "polyline"
            return result

        part = cut(box(80, 50, 12), cylinder(21, 17, -1, 5, 14))
        with patch("project_step.projected_curves", shifted_front):
            self.draw(part, front=(0, 0, 1), right=(1, 0, 0))
        dims = {d["feature"]: d for d in self.dims}
        x = dims["holes/0 定位X"]
        self.assertAlmostEqual(x["measured_mm"], 21, places=8)
        self.assertEqual(x["view"], "top")
        self.assertTrue(x["axes"][0]["tangents"])
        self.assertAlmostEqual(dims["外形 X"]["measured_mm"], 80, places=8)
        self.assertFalse(self.report["coverage_gaps"])
        self.assertEqual(self.report["datum_checks"][0]["verified_views"], ["top"])

        # Neither projection supplies a usable edge. Do not invent a reference
        # at the measured plane, even when the displayed value would be right.
        offsets[(0, 1, 0)] = -0.0004
        with patch("project_step.projected_curves", shifted_front):
            self.draw(part, front=(0, 0, 1), right=(1, 0, 0))
        self.assertEqual(self.report["datum_checks"][0]["verified_views"], [])
        for feature in ("外形 X", "holes/0 定位X"):
            self.assertNotIn(feature, {d["feature"] for d in self.dims})
            self.assertTrue(any(feature in s for s in self.report["coverage_gaps"]))

    def test_oblique_plate_uses_verified_bore_axis(self):
        # A small drilled boss is normal to neither the largest face nor its edges.
        axis = (math.sin(math.radians(10)), 0, math.cos(math.radians(10)))
        block = fuse(box(100, 60, 10), cylinder(24, 22, -4, 8, 19, axis))
        hole = cylinder(24 - axis[0], 22, -4 - axis[2], 3, 21, axis)
        with patch("project_step.projected_curves", wraps=project_step.projected_curves) as project:
            labels = self.draw(cut(block, hole))
        self.assertEqual(project.call_count, 3)
        self.assertEqual(self.report["features"]["holes"], 1)
        self.assertIn("Ø6.00", labels)
        self.assertTrue({"holes/0 定位X", "holes/0 定位Y"} <= {d["feature"] for d in self.dims})
        self.assertTrue(self.report["first_angle"])
        self.assertEqual(self.report["view_choice"]["method"], "verified bore axis")

    def test_flat_on_hub_does_not_duplicate_a_proven_outer_diameter(self):
        # The flat prevents a pure turned-body classification. The flange
        # still has a complete cylindrical rim and an independently drilled bore.
        blank = fuse(cylinder(0, 0, 0, 40, 6), cylinder(0, 0, 6, 26, 8))
        body = cut(blank, box(20, 60, 10, (22, -30, 6)))
        labels = self.draw(cut(body, cylinder(0, 0, -1, 8, 16)))
        self.assertEqual(labels.count("Ø80.00"), 1)
        self.assertNotIn("80.00", labels)
        self.assertNotIn("40.00", labels)
        self.assertEqual(self.report["derived_count"], 2)
        self.assertTrue(self.dims[labels.index("Ø80.00")]["true_diameter"])
        # An eccentric bore must retain its location.
        labels = self.draw(cut(body, cylinder(2, 3, -1, 8, 16)))
        self.assertEqual(sum("定位" in d["feature"] for d in self.dims), 2)

    def test_oblique_bevel(self):
        labels = self.draw(clipped_plate(4, 7))
        self.assertIn("29.74°", labels)
        self.assertIn("4.00", labels)
        self.assertNotIn("C4.00", labels)
        leg = self.dims[labels.index("4.00")]
        # This bevel is on the upper edge. Its witness lines should not
        # cross the entire plate to reach a dimension on the opposite side.
        self.assertGreater(leg["paper_at_mm"][1], max(pt[1] for pt in leg["witness_model_mm"])
                           * self.report["print_scale"])

    def test_bevel_uses_horizontal_neighbour(self):
        labels = self.draw(clipped_plate(7, 4))
        self.assertIn("29.74°", labels)
        self.assertEqual(self.dims[labels.index("4.00")]["kind"], "vertical")

    def test_bevel_in_top_view(self):
        labels = self.draw(clipped_plate(5, 5, side=True))
        self.assertEqual(labels.count("C5.00"), 1)
        self.assertEqual(self.dims[labels.index("C5.00")]["view"], "top")

    def test_unresolved_levels_are_reported(self):
        block = fuse(box(80, 50, 12), box(40, 30, 8, (20, 10, 12)))
        self.draw(cut(block, cylinder(40, 25, -1, 5, 22)))
        for family in ("risers", "step_levels"):
            self.assertGreater(self.report["features"][family], 0)
            for i in range(self.report["features"][family]):
                self.assertTrue(any(s.startswith(f"{family}/{i} ") for s in self.report["coverage_gaps"]))
        self.assertEqual(self.report["draft_state"], "partial")

    def test_back_counterbore(self):
        part = cut(box(100, 60, 16), cylinder(20, 30, 8, 4, 10))
        part = cut(cut(part, cylinder(70, 30, -1, 3, 18)), cylinder(70, 30, -1, 6, 6))
        labels = self.draw(part, "quote")
        self.assertEqual(labels.count("⌴Ø12.00 ↧ 5.00"), 1)
        self.assertEqual(labels.count("Ø6.00"), 1)
        self.assertEqual(labels.count("Ø8.00 ↧ 8.00"), 1)
        self.assertFalse(self.report["coverage_gaps"])

    def test_six_rows_keep_unsectioned_holes(self):
        labels = self.draw(six_rows(), "quote")
        for dia in [5, 7, 9, 11, 8]:
            self.assertEqual(labels.count(f"Ø{dia}.00"), 1, labels)
        self.assertEqual(labels.count("Ø6.00 ↧ 6.00"), 1)

    def test_counterbores_group_only_on_same_entry_side(self):
        for opposed in (True, False):
            with self.subTest(opposed=opposed):
                labels = self.draw(counterbored_pair(opposed))
                seats = [d for d in self.dims if d.get("counterbore")]
                if opposed:
                    self.assertEqual(labels.count("⌴Ø12.00 ↧ 5.00"), 2, labels)
                    self.assertEqual(labels.count("Ø6.00"), 2)
                    self.assertEqual({d["witness_id"] for d in seats}, {"holes/0", "holes/1"})
                    self.assertEqual(len({d["cylinder_face"] for d in seats}), 2)
                    self.assertTrue(all(d["sources"] == [d["witness_id"]] for d in seats))
                else:
                    self.assertEqual(labels.count("2×⌴Ø12.00 ↧ 5.00"), 1, labels)
                    self.assertEqual(labels.count("2×Ø6.00"), 1)
                self.assertFalse(self.report["coverage_gaps"])

    def test_spotfaced_bores_keep_entry_side_and_review(self):
        for opposed in (False, True):
            part = box(100, 60, 16)
            for x, y, z in ((20, 15, -1 if opposed else 15.1), (75, 40, 15.1)):
                part = cut(part, cylinder(x, y, -1, 1.5, 18))
                part = cut(part, cylinder(x, y, z, 2.6, 1.9))
            labels = self.draw(part, mode="quote")
            self.assertEqual(labels.count("2×Ø3.00"), int(not opposed))
            self.assertEqual(labels.count("Ø3.00"), 2 if opposed else 0)
            self.assertEqual(sum("锪平面" in s for s in self.report["coverage_gaps"]), 2)

    def test_common_station_shared_across_views(self):
        part = cut(box(120, 80, 40), cylinder(42, 40, -1, 8, 42))
        part = cut(part, cylinder(-1, 40, 18, 6, 30, (1, 0, 0)))
        self.draw(part, front=(0, 0, 1), right=(1, 0, 0))
        pos = [d for d in self.dims if "定位Y" in d["feature"] and d["displayed"] == ["40.00"]]
        self.assertEqual(len(pos), 1)
        self.assertIn("40.00", [d["displayed"][0] for d in self.dims if "外形" in d["feature"]])


if __name__ == "__main__":
    unittest.main()
