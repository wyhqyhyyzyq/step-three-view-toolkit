"""Check actual DXF witnesses across all pages of the public SLDPRT regressions."""
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import ezdxf
import project

sys.path.insert(0, str(project.ENGINE))
from annotation import verify
from placement import VisibleInk, arrow_pairs, geometry, leader_pairs, linear_pairs

CASES = os.environ.get("SLDPRT_CASES")
CASES_WITH_CONFLICTS = {
    "FTC09": ((60, 61), {"4×R3.18", "2×Ø8.00", "9.53", "44.45", "140.97", "231.14"}),
    "CTC03": ((30, 30), {"R6.35", "91.50", "205.31"}),
    "FTC08": ((39, 39), {"12×R3.05", "186.03", "215.49", "265.02"}),
}


def read(path):
    return json.loads(path.read_bytes())


class LayoutTests(unittest.TestCase):
    def check_job(self, job, part, assist):
        report = read(job / "review.json")
        totals, required = CASES_WITH_CONFLICTS[part]
        self.assertEqual(report["total_dimension_count"], totals[assist])
        self.assertTrue(report["focus"]["resolved_conflicts"])
        self.assertEqual(report["moved_to_focus"], report["focus"]["features"])
        self.assertEqual(len(list(job.glob("*.pdf"))), report["sheet_count"])
        shown = []
        for sheet in job.glob("*.pdf"):
            doc = ezdxf.readfile(sheet.with_suffix(".dxf"))
            meta = report if sheet.stem == "sheet" else report[sheet.stem]
            scale = meta["print_scale"]
            key = "" if sheet.stem == "sheet" else sheet.stem + "_"
            items = read(job / (key + "dimensions.json"))["items"]
            self.assertEqual(len(doc.modelspace().query("DIMENSION")), len(items))
            self.assertAlmostEqual(doc.dimstyles.get("GBT").dxf.dimasz, 4.0)
            visible = VisibleInk(doc, scale)
            shapes = []
            for item in items:
                verify(doc, item)
                shown.extend(item["displayed"])
                shapes.append(geometry(doc.entitydb[item["dimension_handle"]], scale))
                self.assertFalse(visible.hits(shapes[-1][2], item), item["dimension_handle"])
            lines = [s[1] for s in shapes]
            self.assertFalse(arrow_pairs(shapes))
            self.assertFalse(leader_pairs(items, lines))
            self.assertFalse(linear_pairs(items, lines))
        self.assertEqual(len(shown), totals[assist])
        self.assertFalse(required.difference(shown))
        self.assertEqual(report["dxf_dimension_clearance_check"], "passed")
        self.assertEqual(read(job / "geometry.json")["source_format"], "SLDPRT")

    def test_unresolved_layout_keeps_only_conflict_evidence(self):
        evidence = {"conflicts": [{"sheet": "sheet", "kind": "arrow", "handles": ["AA", "BB"]}]}

        def blocked(cmd, *args):
            stage = Path(cmd[-1])
            (stage / "layout_conflicts.json").write_text(json.dumps(evidence))
            (stage / "sheet.dxf").touch()
            return Mock(returncode=1)

        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            job = Mock(scratch=TemporaryDirectory, draw=blocked)
            with self.assertRaisesRegex(ValueError, "标注冲突"):
                project.run_job(root, "auto", {}, job=job)
            path, = (root / "output").iterdir()
            self.assertEqual(read(path), evidence)

    @unittest.skipUnless(CASES and os.environ.get("SLDPRT_FULL_TEST") == "1"
                         and (project.ENGINE.parents[2] / "extras/sldprt").is_dir(), "requires professional fixtures")
    def test_both_modes(self):
        for part in CASES_WITH_CONFLICTS:
            for assist in (False, True):
                with self.subTest(part=part, assist=assist), TemporaryDirectory() as temp:
                    root = Path(temp).resolve()
                    source = next(p for p in Path(CASES).iterdir()
                                  if p.stem == part and p.suffix.lower() == ".sldprt")
                    shutil.copyfile(source, root / source.name)
                    result = project.step(root, source.name, "professional", None, None, assist=assist)
                    self.check_job(root / result["job"], part, assist)


if __name__ == "__main__":
    unittest.main()
