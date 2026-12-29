"""Offline checks for assisted output, immutable parent jobs and exact feature lookup."""

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import ezdxf
from ezdxf.math import Vec2
from project import run_job, step
from review import FEATURE, category, inspect_job
from test_models import box, cut, cylinder, rounded, save, twin_slots

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import create, verify
from assist import pending_diameters
from automatic import auto_job
from job import draw_frame, read
from placement import Layout, reroute_leaders
from sections import named_walls


class FeatureChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        source = cls.root / "fractional.step"
        save(
            cut(box(80, 50, 12), cylinder(25.123456, 20.654321, -1, 25.4 / 6, 14)),
            source,
        )
        cls.brief = step(cls.root, source.name, "professional", None, None, assist=True)
        cls.job = cls.brief["job"]
        cls.folder = cls.root / cls.job

    def test_real_evidence_and_paging(self):
        report = json.loads((self.folder / "review.json").read_bytes())
        self.assertNotIn("coverage_gaps", self.brief)
        self.assertEqual(
            sum(c["count"] for c in self.brief["checks"].values()),
            len(report["coverage_gaps"]),
        )
        self.assertTrue(self.brief["manual_review_required"])
        self.assertEqual(self.brief["warnings"], report["warnings"])
        self.assertEqual(self.brief["linear_crossing_count"], 0)
        for category_name in ("crossings", "linear_crossings", "arrows"):
            self.assertEqual(inspect_job(self.root, self.job, category_name)["items"], [])
        self.assertEqual(category("sheet.dxf 线性尺寸线交叉待核"), "layout")
        [hole] = inspect_job(self.root, self.job, "holes/0")["items"]
        [bore] = hole["sections"]
        self.assertEqual(bore["proof"]["hole"], "holes/0")
        [diameter] = [d for d in hole["dimensions"] if d["displayed"] == ["Ø8.47"]]
        self.assertAlmostEqual(diameter["measured_mm"], 25.4 / 3, places=9)
        self.assertTrue(diameter["points_verified"])
        self.assertEqual(
            set(diameter["edges"]), set(bore["proof"]["parts"][0]["walls"])
        )
        items, offset = [], 0
        while offset is not None:
            result = inspect_job(self.root, self.job, "dimensions", offset, 2)
            items.extend(result["items"])
            offset = result["next_offset"]
        self.assertEqual(
            [d["dimension_handle"] for d in items], report["verified_handles"]
        )

    def test_file_changes_cannot_reuse_verification(self):
        for name in (
            "base.dxf",
            "review.json",
            "sheet.pdf",
            "dimensions.json",
            "quiddity.json",
        ):
            with self.subTest(name=name):
                file = self.folder / name
                original = file.read_bytes()
                try:
                    file.write_bytes(original + b" ")
                    with self.assertRaises(ValueError):
                        inspect_job(self.root, self.job, "holes/0")
                finally:
                    file.write_bytes(original)
        result = self.folder / "result.json"
        original = result.read_bytes()
        try:
            data = json.loads(original)
            data["files"]["sheet.pdf"] = "../foreign.pdf"
            result.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect_job(self.root, self.job)
        finally:
            result.write_bytes(original)

    def test_invalid_requests(self):
        for options in (
            {"limit": 0},
            {"limit": 51},
            {"offset": -1},
            {"feature": "holes/9"},
            {"check": "unknown"},
            {"feature": "dimensions", "check": "section"},
        ):
            with self.assertRaises(ValueError):
                inspect_job(self.root, self.job, **options)
        for path in (
            "../" + self.job,
            self.job + "/..",
            "output/projection-000000000000",
            "",
        ):
            with self.assertRaises(ValueError):
                inspect_job(self.root, path)

    def test_grouped_diameters_are_distinct_from_cut_proofs(self):
        self.assertEqual(
            FEATURE.findall("孔组holes/11与holes/1、holes/10"),
            ["holes/11", "holes/1", "holes/10"],
        )
        self.assertEqual(category("sheet.dxf 引线交叉待核 holes/10 孔径"), "layout")
        p = {
            "bottom": "through",
            "diameter": 25.4 / 3,
            "bore_faces": [19],
            "cbore": {"diameter": 12, "faces": [17]},
        }
        record = {"id": "holes/10", "parameters": p}
        items = [{"feature": "holes/1 孔径", "sources": ["holes/1", "holes/10"]}]
        [missing] = pending_diameters([record], items)
        self.assertEqual(missing["feature"], "holes/10 沉孔直径")
        proof = {"parts": [{"cylinder_face": 17}, {"cylinder_face": 19}]}
        self.assertTrue(named_walls(proof, p))
        proof["parts"].reverse()
        self.assertFalse(named_walls(proof, p))
        proof["parts"].pop()
        self.assertFalse(named_walls(proof, p))


class RadiusChecks(unittest.TestCase):
    def test_center_side_keeps_the_arc_tip_and_rejects_shifted_arrow(self):
        doc = ezdxf.new("R2018", units=4)
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 0.5, auto=True)
        c, direction, radius = Vec2(200, 200), Vec2.from_deg_angle(82), 25.4 / 3
        arc = doc.modelspace().add_arc(c, radius, 75, 89)
        # Same actual arc even when its nearest free label position is behind the centre.
        spec = {
            "kind": "radius",
            "edge_a": arc.dxf.handle,
            "paper_at_mm": list((c - direction * 50) / 2),
        }
        with self.assertRaises(ValueError):
            create(doc, spec, 0.5)
        spec["center_side"] = True
        spec["dimension_handle"] = create(doc, spec, 0.5).dxf.handle
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "arc.dxf"
            doc.saveas(file)
            reopened = ezdxf.readfile(file)
            verify(reopened, spec)
            self.assertEqual(spec["displayed"], ["R8.47"])
            dim = reopened.entitydb[spec["dimension_handle"]]
            self.assertAlmostEqual(dim.get_measurement(), radius, places=10)
            self.assertLess(
                Vec2(dim.dxf.defpoint4).distance(c + direction * radius), 1e-8
            )
            [arrow] = dim.get_geometry_block().query("INSERT")
            arrow.dxf.insert += (0.1, 0, 0)
            with self.assertRaisesRegex(ValueError, "箭头"):
                verify(reopened, spec)


class RecoveryChecks(unittest.TestCase):
    def test_blocked_main_uses_one_matching_view_and_reopens_it(self):
        original = Layout.place

        def full_main(layout, doc, spec, **kwargs):
            if len(layout.limits) > 1 and spec["kind"] == "radius":
                return None
            return original(layout, doc, spec, **kwargs)

        with TemporaryDirectory() as tmp, patch.object(Layout, "place", full_main):
            source = Path(tmp) / "round.step"
            save(rounded(), source)
            stage = Path(tmp) / "new"
            stage.mkdir()
            result = auto_job(
                {"source": str(source), "mode": "quote", "assist": True}, stage
            )
            self.assertEqual(result["recovered_dimensions"], ["fillets/0 圆角"])
            self.assertEqual(result["focus_dimension_count"], 1)
            self.assertEqual(result["unplaced_count"], 0)
            [item] = read(stage / "focus_dimensions.json")["items"]
            doc = ezdxf.readfile(stage / "focus.dxf")
            verify(doc, item)
            self.assertEqual(item["displayed"], ["4×R5.00"])
            self.assertTrue((stage / "focus.pdf").is_file())
            self.assertNotIn(
                item["feature"],
                [d["feature"] for d in read(stage / "dimensions.json")["items"]],
            )

    def test_focus_uses_verified_slot_centres_without_recognising_the_part_twice(self):
        from selection import Selection

        place = Layout.place
        slot = Selection.slot

        def full_main(layout, doc, spec, **kwargs):
            if len(layout.limits) > 1 and spec["feature"].endswith((" 槽宽", " 槽端半径")):
                return None
            return place(layout, doc, spec, **kwargs)

        def once(selection, row, *args):
            self.assertGreater(len(selection.views), 1)
            return slot(selection, row, *args)

        with (
            TemporaryDirectory() as tmp,
            patch.object(Layout, "place", full_main),
            patch.object(Selection, "slot", once),
        ):
            source = Path(tmp) / "slots.step"
            save(twin_slots(), source)
            stage = Path(tmp) / "new"
            stage.mkdir()
            result = auto_job({"source": str(source), "mode": "quote", "assist": True}, stage)
            self.assertEqual(result["unplaced_count"], 0)
            self.assertEqual(result["focus_dimension_count"], 1)
            [item] = read(stage / "focus_dimensions.json")["items"]
            doc = ezdxf.readfile(stage / "focus.dxf")
            verify(doc, item)
            self.assertEqual(item["displayed"], ["2×8.00"])
            self.assertEqual(len(item["sources"]), 2)
            self.assertEqual(len(doc.modelspace().query('LINE[layer=="CENTER"]')), 4)

    def test_reroute_preserves_real_witnesses(self):
        self.route_fixture(False)

    def test_reroute_rejects_a_new_outline_through_a_clear_arrow(self):
        self.route_fixture(True)

    def test_reroute_does_not_turn_a_printed_overlap_into_a_deeper_hit(self):
        self.route_fixture(True, printed=True)

    def route_fixture(self, obstructed, printed=False):
        doc = ezdxf.new("R2018", units=4)
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        doc.layers.new("OUTLINE")
        model = doc.modelspace()
        edge = model.add_line(
            (180, 85), (180, 245), dxfattribs={"layer": "OUTLINE"}
        ).dxf.handle
        rim = model.add_circle(
            (140, 145), 25.4 / 6, dxfattribs={"layer": "OUTLINE"}
        ).dxf.handle
        if obstructed:
            # Neighbour across the previous cheapest ray, well away from its leader stem.
            target = Vec2(140, 145) + Vec2.from_deg_angle(200, 25.4 / 6 + 2)
            model.add_circle(target, 0.65, dxfattribs={"layer": "OUTLINE"})
        if printed:
            # The current arrow is clear of the centreline but overlaps the printed stroke.
            model.add_circle((140 + 25.4 / 6 + 4 + 1 + 0.125, 145), 1,
                             dxfattribs={"layer": "OUTLINE", "lineweight": 50})
        items = [
            {
                "view": "front",
                "kind": "vertical",
                "edge_a": edge,
                "edge_b": edge,
                "point_a": "start",
                "point_b": "end",
                "paper_at_mm": [190, 165],
                "feature": "外形 Y",
            },
            {
                "view": "front",
                "kind": "diameter",
                "edge_a": rim,
                "paper_at_mm": [226, 145],
                "feature": "holes/0 孔径",
            },
        ]
        for spec in items:
            spec["dimension_handle"] = create(doc, spec, 1).dxf.handle
            verify(doc, spec)
        limits = {"front": (125, 85, 180, 245)}
        layout = Layout(doc, 1, limits)
        hits = layout.check_saved(doc, items)
        self.assertEqual(len(hits), 2 if printed else 1)
        if printed:
            [contact] = [h for h in hits if h["kind"] == "outline"]
            self.assertAlmostEqual(contact["circle_gap_mm"], -0.125)
        reroute_leaders(doc, layout, items)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixed.dxf"
            doc.saveas(path)
            saved = ezdxf.readfile(path)
            self.assertFalse(Layout(saved, 1, limits).check_saved(saved, items))
            for spec in items:
                verify(saved, spec)
            self.assertEqual([d["edge_a"] for d in items], [edge, rim])
            self.assertEqual([d["displayed"] for d in items], [["160.00"], ["Ø8.47"]])
            self.assertAlmostEqual(items[1]["measured_mm"], 25.4 / 3, places=10)


class PublicationChecks(unittest.TestCase):
    def test_locked_directory_does_not_rerun_geometry(self):
        rename = Path.rename
        calls = []

        def busy(src, dest):
            calls.append(src)
            if len(calls) == 1:
                error = PermissionError("busy")
                error.winerror = 32
                raise error
            return rename(src, dest)

        def fake_worker(args, **kwargs):
            (Path(args[-1]) / "result.json").write_text("{}", encoding="utf-8")
            return SimpleNamespace(returncode=0)

        with (
            TemporaryDirectory() as tmp,
            patch("project.subprocess.run", side_effect=fake_worker) as worker,
        ):
            root = Path(tmp).resolve()
            with patch.object(Path, "rename", busy):
                result = run_job(root, "projection", {})
            worker.assert_called_once()
            self.assertEqual(len(calls), 2)
            self.assertEqual(list((root / "output").iterdir()), [root / result["job"]])


if __name__ == "__main__":
    unittest.main()
