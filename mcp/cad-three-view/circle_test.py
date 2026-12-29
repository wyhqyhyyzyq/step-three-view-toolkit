"""Real DXF checks for external diameters on verified concentric projected circles."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import ezdxf

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import create, verify
from circle_layout import blocked_groups, replace_group
from job import draw_frame
from placement import Layout


def ring_page(scale=0.5, outer=True):
    doc = ezdxf.new("R2018", units=4)
    draw_frame(doc, {"sha256": "0" * 64, "net_volume_mm3": 1}, scale, auto=True)
    doc.layers.new("OUTLINE", dxfattribs={"lineweight": 50})
    model = doc.modelspace()
    center = (141 / scale, 177 / scale)
    circles = [
        model.add_circle(center, radius, dxfattribs={"layer": "OUTLINE"}).dxf.handle
        for radius in ([3.5687, 5.08, 9] if outer else [3.5687])
    ]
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
