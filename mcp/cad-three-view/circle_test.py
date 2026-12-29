"""Real DXF checks for external diameters on verified concentric projected circles."""

import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import ezdxf

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import create, verify
from assist import finish_placements
from automatic import Selection, Supplement, View
from circle_layout import blocked_groups, minimum_gap, replace_group
from job import draw_frame, read, write
from placement import Layout


def ring_page(scale=0.5, outer=True, stage=None):
    doc = ezdxf.new("R2018", units=4)
    doc.layers.new("OUTLINE", dxfattribs={"lineweight": 50})
    doc.layers.new("HIDDEN", dxfattribs={"lineweight": 25})
    model = doc.modelspace()
    center = (141 / scale, 177 / scale)
    circles = [
        model.add_circle(center, radius, dxfattribs={"layer": "OUTLINE"}).dxf.handle
        for radius in ([3.5687, 5.08, 9] if outer else [3.5687])
    ]
    geo = {"sha256": "0" * 64, "net_volume_mm3": 1}
    if stage:
        view = {"hidden": [], "visible": [{"dxf_handle": h, "type": "circle"} for h in circles],
                "dxf_offset_mm": list(center)}
        # A wide parent limits the permissible zoom to 1:2.
        for side in (-1, 1):
            x = center[0] + side * 146
            e = model.add_line((x, center[1] - 42), (x, center[1] + 42), dxfattribs={"layer": "OUTLINE"})
            view["visible"].append({"dxf_handle": e.dxf.handle, "type": "line"})
        geo["views"] = {"front": view}
        doc.saveas(stage / "projection.dxf")
        write(stage / "geometry.json", geo)
    draw_frame(doc, geo, scale, auto=True)
    specs = []
    for i, role in enumerate(("孔径", "沉孔直径") if outer else ("孔径",)):
        spec = {
            "kind": "diameter", "view": "front", "feature": "holes/1 " + role,
            "edge_a": circles[i], "circle_handles": [circles[i]],
            "expected_mm": 2 * doc.entitydb[circles[i]].dxf.radius,
            "sources": ["holes/1"], "count": 1, "unsectioned": True,
            "paper_at_mm": [[170, 187], [118, 156]][i],
        }
        spec["dimension_handle"] = create(doc, spec, scale).dxf.handle
        verify(doc, spec)
        specs.append(spec)
    return doc, Layout(doc, scale, {"front": (130, 150, 152, 204)}), specs


class CircleTests(unittest.TestCase):
    def test_ring_gap_uses_the_same_printed_weights_as_arrows(self):
        doc, layout, group = ring_page()
        inner = doc.entitydb[group[0]["edge_a"]]
        outer = doc.entitydb[group[1]["edge_a"]]
        radius_gap = layout.scale * (outer.dxf.radius - inner.dxf.radius)
        self.assertAlmostEqual(minimum_gap(doc, layout.scale, group), radius_gap - 0.50)
        inner.dxf.lineweight = 18
        self.assertAlmostEqual(minimum_gap(doc, layout.scale, group), radius_gap - (0.18 + 0.50) / 2)
        outer.dxf.lineweight = -3  # DXF default, independent of the 0.50 mm layer
        self.assertAlmostEqual(minimum_gap(doc, layout.scale, group), radius_gap - (0.18 + 0.25) / 2)

    def test_projected_circle_spans_are_linear_and_traceable(self):
        doc, layout, items = ring_page()
        [group] = blocked_groups(doc, layout.scale, items, {"holes/1"})
        old = [(d["edge_a"], d["sources"], d["displayed"]) for d in items]
        self.assertTrue(replace_group(doc, layout, items, group))
        with TemporaryDirectory() as tmp:
            file = Path(tmp, "circles.dxf")
            doc.saveas(file)
            saved = ezdxf.readfile(file)
            self.assertFalse(saved.audit().has_errors)
            self.assertEqual(len(saved.modelspace().query("DIMENSION")), 2)
            self.assertEqual({d["kind"] for d in items}, {"horizontal", "vertical"})
            self.assertFalse(Layout(saved, layout.scale, layout.limits).check_saved(saved, items))
            for spec, (handle, sources, display) in zip(items, old, strict=True):
                verify(saved, spec)
                self.assertEqual(spec["displayed"], display)
                self.assertEqual(spec["sources"], sources)
                self.assertEqual(spec["edge_a"], handle)
                self.assertEqual(spec["edge_b"], handle)
                self.assertAlmostEqual(spec["measured_mm"], 2 * saved.entitydb[handle].dxf.radius, places=10)
                self.assertTrue(spec["unsectioned"])
                self.assertNotIn("true_diameter", spec)
                self.assertEqual(saved.entitydb[spec["dimension_handle"]].dimtype, 0)
                for change in ({"edge_b": items[1]["edge_a"] if spec is items[0] else items[0]["edge_a"]},
                               {"point_a": "center"}, {"unsectioned": False}, {"true_diameter": True}):
                    with self.assertRaises(ValueError):
                        verify(saved, {**spec, **change})
            # Even a matching numerical span from a different coaxial circle must fail.
            a = items[0]
            wrong = saved.modelspace().add_circle((282, 354), 3.5687, dxfattribs={"layer": "OUTLINE"})
            with self.assertRaises(ValueError):
                h = wrong.dxf.handle
                verify(saved, {**a, "edge_a": h, "edge_b": h, "circle_handles": [h]})

    def test_move_only_after_both_readbacks_and_print_separation(self):
        for mode in ("move", "clear", "one_failed", "print_failed"):
            with self.subTest(mode=mode), TemporaryDirectory() as tmp:
                stage = Path(tmp)
                scale = 0.5 if mode == "clear" else 0.2
                doc, layout, items = ring_page(scale, stage=stage)
                geo = read(stage / "geometry.json")["views"]["front"]
                view = View(doc, geo, "front", {"scale": scale, "view_origins_paper_mm": {"front": [141, 177]}})
                select = Selection(doc, {"front": view}, {})
                select.items = items.copy()
                main = Supplement(select, {"scale": scale}, [], layout, items)
                previous = [(d["feature"], d["edge_a"], d["displayed"]) for d in items]
                base_plan = Layout.plan

                def attempt(self, draft, spec, origin=scale, case=mode, plan=base_plan, **kwargs):
                    if self.scale > origin and case == "one_failed" and spec["feature"].endswith("沉孔直径"):
                        return None
                    return plan(self, draft, spec, **kwargs)

                with patch.object(Layout, "plan", attempt), patch(
                    "circle_layout.print_separated", return_value=False
                ) if mode == "print_failed" else nullcontext():
                    result = finish_placements(stage, main, None, None, ["holes/1"], None, [])
                if mode == "move":
                    self.assertEqual(result["dimension_count"], 2)
                    self.assertEqual(result["print_scale"], 0.5)
                    self.assertEqual(result["parent"], "front")
                    self.assertFalse(items)
                    self.assertFalse(doc.modelspace().query("DIMENSION"))
                    doc = ezdxf.readfile(stage / "focus.dxf")
                    items = read(stage / "focus_dimensions.json")["items"]
                    for d in items:
                        verify(doc, d)
                    self.assertTrue(any("2 / 2" in t.dxf.text for t in doc.modelspace().query("TEXT")))
                    self.assertTrue(any("1 / 2" in t.dxf.text for t in select.doc.modelspace().query("TEXT")))
                else:
                    self.assertIsNone(result)
                    self.assertFalse(list(stage.glob("focus*")))
                    self.assertEqual(len(doc.modelspace().query("DIMENSION")), 2)
                    self.assertEqual(any("印线" in g for g in select.gaps), mode != "clear")
                self.assertEqual([(d["feature"], d["edge_a"], d["displayed"]) for d in items], previous)

    def test_proved_holes_or_radially_accessible_rings_are_ineligible(self):
        doc, layout, items = ring_page()
        self.assertFalse(blocked_groups(doc, layout.scale, items, set()))
        existing = {**items[0], "kind": "horizontal", "true_diameter": True}
        self.assertFalse(blocked_groups(doc, layout.scale, items, {"holes/1"}, [existing]))
        for spec in items:
            spec.pop("unsectioned")
        self.assertFalse(blocked_groups(doc, layout.scale, items, {"holes/1"}))
        doc, layout, items = ring_page(outer=False)
        doc.modelspace().add_circle((285, 355), 1, dxfattribs={"layer": "OUTLINE"})
        self.assertFalse(blocked_groups(doc, layout.scale, items, {"holes/1"}))


if __name__ == "__main__":
    unittest.main()
