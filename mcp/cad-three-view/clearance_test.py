"""Negative real-DXF fixtures for V3-P1-3. No STEP or external applications needed."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import ezdxf
from shapely.geometry import LineString, MultiLineString

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import create, verify
from automatic import clearance_report, draft_state, save_draft
from job import digest, draw_frame, read
from placement import Layout, leader_crossings, ruling


class ClearanceTests(unittest.TestCase):
    def draw(self, side, page="sheet"):
        doc = ezdxf.new("R2018", units=4)
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        for name in ("HIDDEN", "OUTLINE"):
            doc.layers.new(name)
        model = doc.modelspace()
        edge = model.add_line((180, 85), (180, 245), dxfattribs={"layer": "OUTLINE"})
        rim = model.add_circle((140, 145), 25.4 / 6, dxfattribs={"layer": "OUTLINE"})
        items = [
            {
                "view": "front",
                "kind": "vertical",
                "edge_a": edge.dxf.handle,
                "edge_b": edge.dxf.handle,
                "point_a": "start",
                "point_b": "end",
                "paper_at_mm": [190, 165],
                "feature": "外形 Y",
            },
            {
                "view": "front",
                "kind": "diameter",
                "edge_a": rim.dxf.handle,
                "paper_at_mm": [140 + side * 86, 145],
                "feature": "holes/0 孔径",
            },
        ]
        with TemporaryDirectory() as tmp:
            stage = Path(tmp)
            doc.saveas(stage / "base.dxf")
            meta = {
                "scale": 1,
                "hidden_lines": {"omitted": []},
                "thread_marks": [],
                "source_sha256": "0" * 64,
                "sheet_sha256": digest(stage / "base.dxf"),
            }
            for item in items:
                item["dimension_handle"] = create(doc, item, 1).dxf.handle
            # Misleading placement hints must not override the actual saved leader.
            items[1]["paper_at_mm"] = [140 - side * 86, 145]
            selection = SimpleNamespace(doc=doc, views={}, gaps=[])
            layout = Layout(doc, 1, {"front": (125, 85, 180, 245)})
            hits = []
            save_draft(
                selection,
                meta,
                [],
                stage,
                layout,
                items,
                [],
                crossings=hits,
                sheet=page,
            )
            checked = read(stage / "dimensions.json")["items"]
            self.assertAlmostEqual(checked[1]["measured_mm"], 25.4 / 3, places=10)
            self.assertEqual(checked[1]["displayed"], ["Ø8.47"])
            self.assertTrue(all(d["points_verified"] for d in checked))
            return checked, hits, selection.gaps

    def test_crossing_is_not_a_pass(self):
        dims, hits, gaps = self.draw(1, "supplement")
        self.assertEqual(draft_state(dims, gaps)[0], "partial")
        self.assertIn("supplement.dxf 引线交叉待核", gaps[0])
        [hit] = hits
        self.assertEqual(hit["sheet"], "supplement")
        self.assertEqual(hit["handles"], [d["dimension_handle"] for d in dims])
        self.assertEqual(hit["points_paper_mm"], [[190, 145]])

    def test_outline_through_arrow_is_distinct_and_uses_real_group_routes(self):
        for ring in (False, True):
            doc = ezdxf.new("R2018", units=4)
            draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
            m = doc.modelspace()
            hole = m.add_circle((132, 173), 1, dxfattribs={"layer": "OUTLINE"})
            near = m.add_circle((132, 173) if ring else (135, 173), 2 if ring else 1,
                                dxfattribs={"layer": "OUTLINE"})
            m.add_circle((132, 173), 3, dxfattribs={"layer": "HIDDEN"})
            item = {"view": "front", "kind": "diameter", "feature": "holes/0 孔径",
                    "edge_a": hole.dxf.handle, "paper_at_mm": [174, 173]}
            item["dimension_handle"] = create(doc, item, 1).dxf.handle
            verify(doc, item)
            items, limits = [item], {"front": (124, 155, 146, 196)}
            [hit] = Layout(doc, 1, limits).check_saved(doc, items)
            self.assertEqual((hit["kind"], hit["outlines"]), ("outline", [near.dxf.handle]))
            result, _ = clearance_report([hit], True)
            self.assertEqual(result["outline_obstruction_count"], 1)
            self.assertEqual(result["arrow_obstruction_count"], 0)
            self.assertEqual(result["dxf_dimension_clearance_check"], "review_required")
            Layout(doc, 1, limits).clear_radial_tips(doc, items)
            with TemporaryDirectory() as tmp:
                target = Path(tmp, "tips.dxf")
                doc.saveas(target)
                saved = ezdxf.readfile(target)
                self.assertEqual(len(saved.modelspace().query("DIMENSION")), 1)
                self.assertEqual(items[0]["edge_a"], hole.dxf.handle)
                self.assertEqual(len(Layout(saved, 1, limits).check_saved(saved, items)), int(ring))

    def test_printed_circle_gap_in_saved_dxf(self):
        # An actual arrow occupies x=144..148 mm. The neighbour's nearest
        # centreline lies at x=148+distance. The template weights are paper mm.
        for scale, override, distance, blocked in (
            (1, -1, 0.125, True), (0.2, -1, 0.125, True),
            (0.2, -1, 0.25, False), (0.5, -1, 0.250001, False),
            (0.5, 18, 0.125, False), (2, 70, 0.349999, True),
        ):
            with self.subTest(scale=scale, weight=override, distance=distance), TemporaryDirectory() as tmp:
                doc = ezdxf.new("R2018", units=4)
                draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, scale, auto=True)
                doc.layers.new("OUTLINE", dxfattribs={"lineweight": 50})
                m = doc.modelspace()
                rim = m.add_circle((140 / scale, 145 / scale), 4 / scale, dxfattribs={"layer": "OUTLINE"})
                near = m.add_circle(((149 + distance) / scale, 145 / scale), 1 / scale,
                                    dxfattribs={"layer": "OUTLINE", "lineweight": override})
                m.add_circle((146 / scale, 145 / scale), 1 / scale,
                             dxfattribs={"layer": "OUTLINE", "invisible": 1})
                item = {"view": "front", "kind": "diameter", "feature": "holes/0 孔径",
                        "edge_a": rim.dxf.handle, "paper_at_mm": [174, 145]}
                item["dimension_handle"] = create(doc, item, scale).dxf.handle
                target = Path(tmp, "width.dxf")
                doc.saveas(target)
                saved = ezdxf.readfile(target)
                verify(saved, item)
                limits = {"front": (130, 135, 155, 155)}
                items = [item]
                hits = Layout(saved, scale, limits).check_saved(saved, items)
                self.assertEqual(len(hits), int(blocked))
                if blocked:
                    [hit] = hits
                    self.assertEqual(hit["outlines"], [near.dxf.handle])
                    self.assertEqual(hit["handles"], [item["dimension_handle"]])
                    self.assertAlmostEqual(hit["circle_gap_mm"], distance - (50 if override == -1 else override) / 200)
                    Layout(saved, scale, limits).clear_radial_tips(saved, items)
                    saved.saveas(target)
                    final = ezdxf.readfile(target)
                    verify(final, items[0])
                    self.assertEqual(items[0]["edge_a"], rim.dxf.handle)
                    self.assertFalse(Layout(final, scale, limits).check_saved(final, items))

    def test_circle_contact_exempts_only_target_and_counts_once_per_pair(self):
        doc = ezdxf.new("R2018", units=4)
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        doc.layers.new("OUTLINE", dxfattribs={"lineweight": 50})
        m = doc.modelspace()
        target, other, across = [
            m.add_circle(c, r, dxfattribs={"layer": "OUTLINE"}).dxf.handle
            for c, r in [((140, 145), 4), ((140, 145), 4), ((146, 145), 1)]
        ]
        item = {"view": "front", "kind": "diameter", "feature": "holes/0 孔径",
                "edge_a": target, "paper_at_mm": [174, 145]}
        item["dimension_handle"] = create(doc, item, 1).dxf.handle
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "pairs.dxf")
            doc.saveas(path)
            saved = ezdxf.readfile(path)
            verify(saved, item)
            hits = Layout(saved, 1, {"front": (130, 135, 155, 155)}).check_saved(saved, [item])
        self.assertCountEqual([hit["outlines"] for hit in hits], [[other], [across]])
        self.assertTrue(all(hit["handles"] == [item["dimension_handle"]] for hit in hits))
        self.assertEqual(clearance_report(hits, True)[0]["outline_obstruction_count"], 2)

    def test_clear_leader(self):
        dims, hits, gaps = self.draw(-1)
        self.assertEqual((hits, gaps), ([], []))
        self.assertEqual(draft_state(dims, gaps)[0], "ready_for_review")

    def test_outside_dimension_lines_are_checked_and_rerouted_in_paper_mm(self):
        scale = 0.5
        doc = ezdxf.new("R2018", units=4)
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, scale, auto=True)
        for name in ("HIDDEN", "OUTLINE"):
            doc.layers.new(name)
        m = doc.modelspace()
        width, height = 50.8 / 3, 25.4 / 3
        walls = [
            m.add_line(
                (x, 180), (x, 180 - height), dxfattribs={"layer": "OUTLINE"}
            ).dxf.handle
            for x in (280 - width / 2, 280 + width / 2)
        ]
        items = [
            {
                "view": "top",
                "kind": "horizontal",
                "feature": "bosses/3 凸台直径",
                "edge_a": walls[0],
                "edge_b": walls[1],
                "point_a": "start",
                "point_b": "start",
                "true_diameter": True,
                "cylinder_face": 5,
                "paper_at_mm": [140, 71],
                "text_at_mm": [121, 73.35],
            },
            {
                "view": "top",
                "kind": "vertical",
                "feature": "bosses/3 凸台高度",
                "edge_a": walls[0],
                "edge_b": walls[0],
                "point_a": "start",
                "point_b": "end",
                "paper_at_mm": [110, 90 - height / 4],
                "text_at_mm": [107.65, 65],
            },
        ]
        limits = {"top": (120, 81, 160, 102)}
        with TemporaryDirectory() as tmp:
            stage = Path(tmp)
            doc.saveas(stage / "base.dxf")
            meta = {
                "scale": scale,
                "hidden_lines": {"omitted": []},
                "thread_marks": [],
                "source_sha256": "0" * 64,
                "sheet_sha256": digest(stage / "base.dxf"),
            }
            selection = SimpleNamespace(doc=doc, views={}, gaps=[])
            for d in items:
                d["dimension_handle"] = create(doc, d, scale).dxf.handle
            hits = []
            layout = Layout(doc, scale, limits)
            save_draft(
                selection, meta.copy(), [], stage, layout, items, [], crossings=hits
            )
            [hit] = hits
            self.assertEqual(hit["kind"], "linear")
            summary, findings = clearance_report(hits, True)
            self.assertEqual(summary["leader_crossing_count"], 0)
            self.assertEqual(summary["linear_crossing_count"], 1)
            self.assertEqual(
                summary["dxf_dimension_clearance_check"], "review_required"
            )
            self.assertEqual(
                findings, {"leader_crossings": [], "linear_crossings": hits, "arrow_obstructions": [], "outline_obstructions": []}
            )
            self.assertEqual(hit["points_paper_mm"], [[110, 71]])
            self.assertEqual(hit["displayed"], [["Ø16.93"], ["8.47"]])
            self.assertIn("线性尺寸线交叉", selection.gaps[0])
            self.assertEqual(draft_state(items, selection.gaps)[0], "partial")
            original = read(stage / "dimensions.json")["items"]
            blocked = Layout(
                doc,
                scale,
                {
                    **limits,
                    "right": (145, 46, 210, 77),
                    "above": (92, 90, 117, 152),
                },
            )
            blocked.separate_rulers(doc, items)
            self.assertEqual(items, original)
            self.assertEqual(len(blocked.check_saved(doc, items)), 1)
            layout.separate_rulers(doc, items)
            clean = []
            save_draft(selection, meta, [], stage, layout, items, [], crossings=clean)
            self.assertFalse(clean)
            self.assertEqual(len(doc.modelspace().query("DIMENSION")), 2)
            for a, b in zip(original, items, strict=True):
                for key in (
                    "feature",
                    "displayed",
                    "edge_a",
                    "edge_b",
                    "paper_at_mm",
                    "measured_mm",
                ):
                    self.assertEqual(a[key], b[key])

    def test_reroute_must_not_promote_a_witness_only_hit_to_the_ruler(self):
        lines = MultiLineString([[(1, 1), (8, 1)], [(1, -3), (1, 3)]])
        witness_only = LineString([(0, -1), (3, -1)])
        new_hit = LineString([(4, -1), (4, 2)])
        self.assertTrue(witness_only.crosses(lines) and new_hit.crosses(lines))
        self.assertFalse(witness_only.crosses(ruling("horizontal", lines)))
        self.assertTrue(new_hit.crosses(ruling("horizontal", lines)))

    def test_linear_pairs_exclude_witness_lines_self_and_end_contacts(self):
        from placement import linear_pairs

        a = MultiLineString([[(1, 1), (10, 1)], [(1, -4), (1, 4)], [(2, 1), (6, 1)]])
        b = MultiLineString([[(1, 0), (12, 0)], [(10, 1), (10, 3)]])
        dims = [{"kind": "horizontal"}, {"kind": "vertical"}]
        self.assertFalse(linear_pairs(dims, [a, b]))
        c = MultiLineString([[(4, 0), (4, 3)], [(8, 0), (8, 2)]])
        self.assertEqual(linear_pairs(dims, [a, c]), {(0, 1): {(4, 1), (8, 1)}})
        self.assertFalse(linear_pairs([dims[0]], [a]))
        self.assertFalse(linear_pairs([], []))

    def test_contacts_and_linear_extensions_are_not_leader_crossings(self):
        a = LineString([(0, 0), (1, 0)])
        b = LineString([(1, 0), (2, 1)])
        c = LineString([(0.5, -1), (0.5, 1)])
        self.assertFalse(
            leader_crossings([{"kind": "radius"}, {"kind": "diameter"}], [a, b])
        )
        self.assertFalse(
            leader_crossings([{"kind": "horizontal"}, {"kind": "vertical"}], [a, c])
        )
        self.assertFalse(leader_crossings([], []))


if __name__ == "__main__":
    unittest.main()
