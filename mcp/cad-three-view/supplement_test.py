"""Supplemental dimension chains on a shared datum, with real rendered DXF blocks."""

import sys
import unittest
from functools import partial
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import ezdxf

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import create, verify
from automatic import Supplement, clearance_report, place_dimensions
from job import draw_frame
from placement import Layout, reroute_leaders


def drawing(stop, scale=1, horizontal=False):
    doc = ezdxf.new("R2018", units=4)
    draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, scale, auto=True)
    model = doc.modelspace()

    def point(x, y):
        return (y / scale, x / scale) if horizontal else (x / scale, y / scale)

    datum = model.add_line(point(90, 100), point(197, 100))
    slot = model.add_line(point(140, 115), point(140, 134))
    spec = {
        "view": "front",
        "kind": "horizontal" if horizontal else "vertical",
        "sides": [1],
    }
    items = [
        {
            **spec,
            "feature": "slots/7 槽长",
            "edge_a": slot.dxf.handle,
            "point_a": "start",
            "edge_b": slot.dxf.handle,
            "point_b": "end",
            "expected_mm": 19 / scale,
            "sources": ["slots/7"],
        }
    ]
    for i, y in enumerate((162, 171, 186)):
        hole = model.add_circle(point(125, y), 2 / scale)
        items.append(
            {
                **spec,
                "feature": f"holes/{i} 定位" + ("X" if horizontal else "Y"),
                "edge_a": datum.dxf.handle,
                "point_a": "start",
                "edge_b": hole.dxf.handle,
                "point_b": "center",
                "expected_mm": (y - 100) / scale,
                "sources": [f"holes/{i}", f"holes/{i + 5}"],
            }
        )
    # A cut mark beyond the last legal lane. The primary page has no free lane.
    model.add_line(point(stop, 70), point(stop, 230), dxfattribs={"layer": "CUT"})
    bounds = (100, 90, 196, 197) if horizontal else (90, 100, 197, 196)
    select = SimpleNamespace(doc=doc, views={}, gaps=[], items=items)
    return Supplement(
        select, {}, [{"parent": "front"}], Layout(doc, scale, {"front": bounds}), []
    )


class SupplementTests(unittest.TestCase):
    def test_displaced_seat_uses_only_a_matching_section_member(self):
        from section_visibility import verify_walls

        page = drawing(240)
        doc = page.select.doc
        model = doc.modelspace()
        doc.layers.new("SECTION")
        walls = [
            model.add_line((x, y), (x, z), dxfattribs={"layer": "SECTION"}).dxf.handle
            for x, y, z in ((310, 170, 182), (326, 182, 170), (313, 150, 170), (323, 170, 150))
        ]
        seat = dict(cylinder_face=17, walls=walls[:2], diameter_mm=16, ends_3d=[[318, 170, 0], [318, 182, 0]])
        bore = dict(cylinder_face=20, walls=walls[2:], diameter_mm=10, ends_3d=[[318, 150, 0], [318, 170, 0]])
        section = dict(id="C-C", parent="front", kind="section_view", outline=walls, offset_mm=[0, 0],
                       screen_right=[1, 0, 0], screen_up=[0, 1, 0], normal_toward_viewer=[0, 0, 1],
                       origin_3d=[0, 0, 0], bores=[dict(hole="holes/1", parts=[seat, bore])])
        page.sections = [section]
        page.layout = Layout(doc, 1, {"section_C": (300, 150, 336, 182)})
        spec = dict(view="section_A", kind="horizontal", feature="holes/0 沉孔直径",
                    true_diameter=True, counterbore=True, expected_mm=16, depth_mm=12,
                    witness_id="holes/0", sources=["holes/0", "holes/1"], count=2, cylinder_face=3,
                    edge_a="BAD1", edge_b="BAD2", point_a="start", point_b="end", sides=[1, -1])
        for bad in (dict(sources=["holes/0", "holes/2"]), dict(depth_mm=12.001), dict(expected_mm=16.001)):
            self.assertFalse(page.place({**spec, **bad}))
        self.assertFalse(page.items)
        self.assertTrue(page.place(spec))
        item, = page.items
        with TemporaryDirectory() as temp:
            path = Path(temp) / "seat.dxf"
            doc.saveas(path)
            saved = ezdxf.readfile(path)
        verify_walls(saved, section)
        verify(saved, item)
        self.assertEqual(item["displayed"], ["2×⌴Ø16.00 ↧ 12.00"])
        self.assertEqual((item["view"], item["witness_id"], item["cylinder_face"]), ("section_C", "holes/1", 17))
        self.assertEqual([item["edge_a"], item["edge_b"]], walls[:2])

    def replay(self, stop, scale=1, horizontal=False):
        main, extra = (drawing(limit, scale, horizontal) for limit in (202, stop))
        expected = main.select.items.copy()
        placed, derived = place_dimensions(main.select, main.layout, {}, extra)
        self.assertFalse(placed or derived)
        with TemporaryDirectory() as folder:
            target = Path(folder) / "test.dxf"
            extra.select.doc.saveas(target)
            reopened = ezdxf.readfile(target)
            self.assertFalse(reopened.audit().has_errors)
            self.assertEqual(
                len(extra.items), len(reopened.modelspace().query("DIMENSION"))
            )
            for item in extra.items:
                verify(reopened, item)
            self.assertFalse(
                Layout(reopened, scale, extra.layout.limits).check_saved(
                    reopened, extra.items
                )
            )
        return main, extra, expected

    def test_chain_preserves_group_and_geometry(self):
        for scale, horizontal in ((1, False), (0.5, True)):
            with self.subTest(scale=scale, horizontal=horizontal):
                main, extra, expected = self.replay(
                    230 if horizontal else 226, scale, horizontal
                )
                self.assertFalse(main.select.gaps or main.select.items)
                self.assertEqual(len(extra.items), len(expected))
                for given, actual in zip(expected, extra.items, strict=True):
                    for key in (
                        "view",
                        "feature",
                        "edge_a",
                        "point_a",
                        "edge_b",
                        "point_b",
                        "sources",
                    ):
                        self.assertEqual(actual[key], given[key])
                    self.assertAlmostEqual(
                        actual["measured_mm"], given["expected_mm"], places=10
                    )
                lanes = [item["paper_at_mm"][int(horizontal)] for item in extra.items]
                self.assertTrue(all(5 <= b - a <= 10 for a, b in pairwise(lanes)))

    def test_crossed_location_transfers_once_but_never_breaks_a_dependency(self):
        for required in (False, True):
            main, extra = drawing(300), drawing(300)
            doc = main.select.doc
            spec = main.select.items[-1]
            items = [{**spec, "paper_at_mm": [207, 143]}]
            for i, y in enumerate((115, 170)):
                edge = doc.modelspace().add_circle((140, y), 4)
                items.append(
                    {
                        "feature": f"holes/{i} 孔径",
                        "view": "front",
                        "kind": "diameter",
                        "edge_a": edge.dxf.handle,
                        "paper_at_mm": [230, y],
                    }
                )
            for d in items:
                d["dimension_handle"] = create(doc, d, 1).dxf.handle
                verify(doc, d)
            self.assertEqual(len(main.layout.check_saved(doc, items)), 2)
            deps = {spec["feature"]} if required else set()
            reroute_leaders(
                doc,
                main.layout,
                items,
                transfer=partial(extra.transfer_location, main.select, required=deps),
            )
            self.assertEqual(len(items) + len(extra.items), 3)
            self.assertEqual(len(doc.modelspace().query("DIMENSION")), len(items))
            self.assertEqual(len(extra.items), int(not required))
            if not required:
                [moved] = extra.items
                verify(extra.select.doc, moved)
                self.assertEqual(moved["sources"], spec["sources"])
                self.assertAlmostEqual(moved["measured_mm"], spec["expected_mm"])
                self.assertFalse(
                    Layout(doc, 1, main.layout.limits).check_saved(doc, items)
                )

    def test_short_width_fits_without_losing_locations(self):
        extra = drawing(245, horizontal=True)
        doc = extra.select.doc
        for d in extra.select.items[1:]:
            self.assertTrue(extra.place(d))
        arc = doc.modelspace().add_arc((128, 152), 3.175, 0, 180).dxf.handle
        partner = doc.modelspace().add_arc((128, 130), 3.175, 180, 360).dxf.handle
        spec = {
            "feature": "slots/4 槽宽",
            "view": "front",
            "kind": "horizontal",
            "edge_a": arc,
            "edge_b": arc,
            "point_a": "west",
            "point_b": "east",
            "sides": [1],
            "slot_ends": [arc, partner],
            "plan_hints": [],
            "sources": ["slots/4"],
            "expected_mm": 6.35,
        }
        self.assertIsNone(extra.layout.place(doc, spec))
        self.assertTrue(extra.place(spec))
        self.assertEqual(len(doc.modelspace().query("DIMENSION")), 4)
        self.assertEqual(
            [d["displayed"] for d in extra.items],
            [["6.35"], ["62.00"], ["71.00"], ["86.00"]],
        )
        self.assertFalse(Layout(doc, 1, extra.layout.limits).check_saved(doc, extra.items))

    def shared_axes(self):
        main, extra = drawing(300), drawing(300)
        doc = main.select.doc
        model = doc.modelspace()
        group, originals = [], {}
        for i, spec in enumerate(main.select.items[1:3]):
            y, x = 105 + i * 2, 207 + i * 7
            for page in (main, extra):
                page.select.doc.entitydb[spec["edge_b"]].dxf.center = (125 + i * 20, y)
            axis = model.add_line((140, y), (160, y), dxfattribs={"layer": "CENTER"})
            record = {
                "circle": spec["edge_b"],
                "tangents": [
                    model.add_line((140, y + dy), (160, y + dy)).dxf.handle for dy in (-2, 2)
                ],
                "coordinate_mm": y,
                "direction": 1,
                "axis_handle": axis.dxf.handle,
                "circle_origin_mm": 0,
                "circle_direction": 1,
                "coordinate_sign": 1,
                "axis_origin_mm": 0,
            }
            spec["expected_mm"] = y - 100
            d = dict(spec, axes=[record], edge_b=axis.dxf.handle, point_b="axis", sides=[1, -1],
                     paper_at_mm=[x, (y + 100) / 2], text_at_mm=[x - 2.35, 75])
            d["dimension_handle"] = create(doc, d, 1).dxf.handle
            verify(doc, d)
            originals[spec["feature"]] = (spec, spec.copy())
            group.append(d)
        return main, extra, group, originals

    def test_arrow_transfer_requires_original_circle_and_no_dependency(self):
        main, extra, items, originals = self.shared_axes()
        first, second = list(originals)
        blocked = {(0, 1)}
        extra.restore_centres(main.select, items, originals, set(originals), blocked)
        self.assertFalse(extra.items)
        direct = originals[first][1]
        real_circle = direct["edge_b"]
        direct["edge_b"] = originals[second][1]["edge_b"]
        extra.restore_centres(main.select, items, originals, {second}, blocked)
        self.assertFalse(extra.items)
        direct["edge_b"] = real_circle
        extra.restore_centres(main.select, items, originals, {second}, blocked)
        [moved] = extra.items
        self.assertEqual(moved["edge_b"], real_circle)
        self.assertEqual(moved["point_b"], "center")
        self.assertEqual(moved["sources"], direct["sources"])
        self.assertEqual(moved["displayed"], ["5.00"])
        self.assertEqual(len(items), 1)
        self.assertEqual(len(main.select.doc.modelspace().query("DIMENSION")), 1)
        verify(extra.select.doc, moved)

    def test_shared_axis_arrows_split_without_changing_their_tangents(self):
        main, extra, group, originals = self.shared_axes()
        doc, layout = main.select.doc, main.layout
        axes = [d["axes"] for d in group]
        self.assertTrue(layout.arrow_clash(doc, group, group))
        extra.separate_arrows(main.select, layout, group, originals, set())
        self.assertFalse(layout.arrow_clash(doc, group, group))
        self.assertEqual([d["axes"] for d in group], axes)
        self.assertEqual([d["displayed"] for d in group], [["5.00"], ["7.00"]])
        self.assertFalse(Layout(doc, 1, layout.limits).check_saved(doc, group))

    def test_counterbore_extension_cannot_run_through_the_bore_arrow(self):
        doc = ezdxf.new("R2018", units=4)
        draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, 1, auto=True)
        model = doc.modelspace()
        items = []
        for i, width in enumerate((3, 5)):
            edges = [
                model.add_line(
                    (x, 125), (x, 137), dxfattribs={"layer": "SECTION"}
                ).dxf.handle
                for x in (270 - width / 2, 270 + width / 2)
            ]
            item = {
                "feature": "holes/0 " + ("沉孔直径" if i else "孔径"),
                "view": "section_A",
                "kind": "horizontal",
                "true_diameter": True,
                "cylinder_face": i,
                "edge_a": edges[0],
                "edge_b": edges[1],
                "point_a": "start",
                "point_b": "start",
                "counterbore": bool(i),
                "paper_at_mm": [270, 115 - 7 * i],
                "sides": [1, -1],
                "text_at_mm": [295, 117.35 - 7 * i],
                "expected_mm": width,
            }
            item["dimension_handle"] = create(doc, item, 1).dxf.handle
            verify(doc, item)
            items.append(item)
        layout = Layout(doc, 1, {"section_A": (236, 125, 286, 137)})
        self.assertTrue(layout.arrow_clash(doc, items, items))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "arrows.dxf"
            doc.saveas(path)
            prior = ezdxf.readfile(path)
            hits = Layout(prior, 1, layout.limits).check_saved(prior, items)
            [hit] = hits
            self.assertEqual(hit["kind"], "arrow")
            self.assertEqual(len(hit["points_paper_mm"]), 2)
            summary, details = clearance_report(hits, True)
            self.assertEqual(summary["leader_crossing_count"], 0)
            self.assertEqual(summary["linear_crossing_count"], 0)
            self.assertEqual(summary["arrow_obstruction_count"], 1)
            self.assertEqual(summary["dxf_dimension_clearance_check"], "review_required")
            self.assertEqual(details["arrow_obstructions"], [hit])
        layout.separate_counterbores(doc, items)
        self.assertFalse(layout.arrow_clash(doc, items, items))
        self.assertEqual({d["measured_mm"] for d in items}, {3, 5})
        self.assertEqual(len(model.query("DIMENSION")), 2)
        self.assertFalse(Layout(doc, 1, layout.limits).check_saved(doc, items))

    def test_different_parents_never_share_references(self):
        main, extra = drawing(202), drawing(232)
        extra.sections[0]["parent"] = "left"
        place_dimensions(main.select, main.layout, {}, extra)
        self.assertEqual(len(main.select.gaps), 4)
        self.assertFalse(
            extra.items or extra.select.doc.modelspace().query("DIMENSION")
        )

    def test_last_label_cannot_overlap_cut(self):
        # Horizontal labels need space above the last line. A partial chain is rejected.
        main, extra, _ = self.replay(226, scale=0.5, horizontal=True)
        self.assertEqual(len(main.select.gaps), 3)
        self.assertEqual(len(extra.items), 1)
        self.assertAlmostEqual(extra.items[0]["text_at_mm"][0], 105.5)

    def test_insufficient_room_preserves_original_dimension_and_gaps(self):
        main, extra, expected = self.replay(222)
        self.assertEqual(main.select.items, expected[1:])
        self.assertEqual(
            main.select.gaps, [s["feature"] + " 未能无冲突排布" for s in expected[1:]]
        )
        [slot] = extra.items
        self.assertLess(slot["text_at_mm"][1], slot["paper_at_mm"][1])
        self.assertEqual(slot["displayed"], ["19.00"])


if __name__ == "__main__":
    unittest.main()
