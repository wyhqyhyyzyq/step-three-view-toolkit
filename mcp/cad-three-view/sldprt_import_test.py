"""Offline importer regressions. External cases must be supplied separately."""
import json
import math
import os
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
EXTRA = ROOT / "extras/sldprt"
CASES = os.environ.get("SLDPRT_CASES")
if EXTRA.is_dir():
    sys.path.insert(0, str(EXTRA))
    import sldprt_import as importer


@unittest.skipUnless(EXTRA.is_dir(), "professional only")
class ImportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.src = self.folder / "a & [b].SlDpRt"
        self.src.write_bytes(bytes(1024))

    def rejected(self, message, name="reject"):
        dest = self.folder / name
        dest.mkdir()
        with self.assertRaisesRegex(ValueError, message):
            importer.convert_sldprt(self.src, dest)
        path = dest / "conversion/report.json"
        report = json.loads(path.read_bytes())
        self.assertFalse(report["accepted"])
        self.assertTrue(report["manual_review_required"])
        self.assertIn(importer.REQUEST_STEP, report["warnings"])
        self.assertEqual(list(dest.rglob("*.*")), [path])
        return report

    def test_missing_node_and_vendor_are_explicit(self):
        with patch.dict(os.environ, CAD_SLDPRT_NODE=str(self.folder / "missing/node.exe")):
            self.rejected("Node.js")
        with patch.object(importer, "VENDOR", self.folder):
            self.rejected("清单", "vendor")

    def test_suffix_size_and_forged_part(self):
        with patch.object(importer, "_dependencies", return_value=None):
            self.rejected("源件核验失败")
            self.src.write_bytes(b"")
            self.rejected("长度异常", "empty")
            self.src = self.src.rename(self.src.with_suffix(".sldasm"))
            self.rejected("仅接受", "assembly")

    def test_timeout_kills_child_and_reuse_is_forbidden(self):
        with patch.object(importer, "_dependencies", return_value=None), \
                patch.dict(importer.TIMEOUT, source=0):
            self.rejected("超时")
        base = self.folder / "reject"
        report = base / "conversion/report.json"
        before = report.read_bytes()
        with self.assertRaisesRegex(ValueError, "禁止复用"):
            importer.convert_sldprt(self.src, base)
        self.assertEqual(before, report.read_bytes())

    def test_cancel_does_not_publish_partial_files(self):
        with patch.object(importer, "_dependencies", return_value=None), \
                patch.object(importer, "_run", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            importer.convert_sldprt(self.src, self.folder)
        self.assertEqual(list(self.folder.iterdir()), [self.src])

    def test_approximation_and_single_route_cannot_pass(self):
        native = dict(ok=True, warnings=[], step=dict(fittedCurves=1, fittedSurfaces=0,
                                                      maxError=0, tolerantEdges=0, maxEdgeGap=0))
        stages = dict(source={}, native=native, independent=dict(ok=True, warnings=[]),
                      geometry=dict(accepted=True))
        with self.assertRaisesRegex(ValueError, "拟合"):
            importer._verify(stages)
        stages["independent"]["ok"] = False
        with self.assertRaisesRegex(ValueError, "两路"):
            importer._verify(stages)

    @unittest.skipUnless(CASES, "external public SLDPRT_CASES not supplied")
    def test_originals_same_name_and_changed_during_conversion(self):
        cases = {p.stem: p for p in Path(CASES).iterdir() if p.suffix.lower() == ".sldprt"}
        reports = []
        for n in ("FTC11", "extrude_up_to_vertex_high"):
            dest = self.folder / n
            dest.mkdir()
            src = dest / self.src.name
            shutil.copyfile(cases[n], src)
            step, report = importer.convert_sldprt(src, dest)
            self.assertEqual(importer._sha(step), report["step_sha256"])
            self.assertEqual(importer._sha(src), report["source_sha256"])
            self.assertTrue(report["accepted"] and report["review_required"])
            reports.append(report)
        self.assertEqual(reports[0]["selected_stage"], "independent")
        self.assertAlmostEqual(reports[0]["stages"]["geometry"]["left"]["volume_mm3"], 5129.385852, places=5)
        self.assertEqual(len(reports[1]["stages"]["geometry"]["pairs"]), 2)
        for field in ("source_sha256", "step_sha256", "report", "step"):
            self.assertNotEqual(reports[0][field], reports[1][field])
        shutil.copyfile(cases["FTC11"], self.src)
        verify = importer._verify

        def change(stages):
            verify(stages)
            self.src.write_bytes(b"changed")

        with patch.object(importer, "_verify", side_effect=change):
            self.rejected("发生变化")
        self.assertEqual(importer._sha(Path(reports[0]["step"])), reports[0]["step_sha256"])

    @unittest.skipUnless(CASES and os.environ.get("SLDPRT_FULL_TEST") == "1", "optional full public test")
    def test_all_originals(self):
        seen = set()
        results = {}
        for src in Path(CASES).iterdir():
            if src.suffix.lower() != ".sldprt":
                continue
            seen.add(importer._sha(src))
            dest = self.folder / src.stem
            dest.mkdir()
            try:
                _, report = importer.convert_sldprt(src, dest)
            except ValueError:
                report = json.loads((dest / "conversion/report.json").read_bytes())
                self.assertFalse(report["accepted"])
                self.assertFalse(list(dest.rglob("*.step")))
            results[src.stem] = report
        self.assertEqual(len(seen), 21)
        self.assertTrue(results["FTC11"]["accepted"])
        for name in ("CTC01", "CTC02", "CTC04", "CTC05", "FTC07", "FTC10", "two_configurations", "C15_torus"):
            self.assertFalse(results[name]["accepted"], name)
        self.assertAlmostEqual(results["FTC07"]["stages"]["geometry"]["volume_delta_mm3"], 955.483765, places=4)
        self.assertTrue(results["CTC05"]["stages"]["independent"]["warnings"])
        ellipse = results["sketch_ellipse"]["stages"]["native"]
        self.assertAlmostEqual(ellipse["volume_mm3"], math.pi * 5 * 2.5 * 5, places=8)


if __name__ == "__main__":
    unittest.main()
