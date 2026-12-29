"""Supplemental dimension chains on a shared datum, with real rendered DXF blocks."""

import sys
import unittest
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import ezdxf

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

from annotation import verify
from automatic import Supplement, place_dimensions
from job import draw_frame
from placement import Layout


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
