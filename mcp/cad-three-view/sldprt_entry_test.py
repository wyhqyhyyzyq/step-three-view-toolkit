"""Entry isolation and drawing provenance tests, independent of external CAD fixtures."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import ANY, patch

import project
from review import inspect_job
from test_models import box, save

ROOT = Path(__file__).resolve().parents[2]


class EntryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "part.SlDpRt"
        self.source.write_bytes(b"entry test only")

    def test_no_converter_for_quote_projection_or_step(self):
        with patch("project.import_part") as importer, patch("project.run_job") as job:
            for mode in ("quote", None):
                with self.assertRaisesRegex(ValueError, "仅限专业版"):
                    project.step(self.root, self.source.name, mode, None, None)
            with patch("project.ENGINE", self.root / "mcp/cad-three-view/engine"):
                with self.assertRaisesRegex(ValueError, "仅限专业版"):
                    project.step(self.root, self.source.name, "professional", None, None, assist=True)
            for suffix in (".sldasm", ".slddrw", ".sldprt.txt"):
                file = self.source.with_suffix(suffix)
                file.write_bytes(b"unsupported")
                with self.assertRaises(ValueError):
                    project.step(self.root, file.name, "professional", None, None)
            job.assert_not_called()
            for suffix in (".STEP", ".stp"):
                file = self.source.with_suffix(suffix)
                file.touch()
                project.step(self.root, file.name, "professional", None, None)
                self.assertEqual(job.call_args.args[2]["source"], str(file))
            importer.assert_not_called()

    @unittest.skipUnless((ROOT / ".agents/skills/gbt-precision-drawing").is_dir(), "professional only")
    def test_conversion_rejection_never_launches_geometry(self):
        with patch("project.import_part", side_effect=ValueError("conversion blocked")) as importer, \
                patch("project.run_job") as job:
            for assist in (False, True):
                with self.assertRaisesRegex(ValueError, "conversion blocked"):
                    project.step(self.root, self.source.name, "professional", None, None, ["libs"], assist=assist)
                importer.assert_called_with(self.root, self.source, ["libs"], job=ANY)
            job.assert_not_called()

    @unittest.skipUnless((ROOT / ".agents/skills/gbt-precision-drawing").is_dir(), "professional only")
    def test_conversion_evidence_survives_assist_and_guards_publication(self):
        # Test only the interface to the automatic engine. This generated STEP
        # is not a conversion accuracy fixture.
        step = self.root / "part.step"
        save(box(23, 15, 25.4 / 3), step)
        report = self.root / "conversion.json"
        conversion = dict(warnings=["conversion warning"], accepted=True, review_required=True,
                          manual_review_required=True, status="review_required")
        for key, file in (("source", self.source), ("step", step)):
            conversion[key] = file.name
            conversion[key + "_sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
        origin = dict(configurations=[dict(id=0, name="Default", active=True, stamp=1)], xt_length_unit="m")
        digest = conversion["step_sha256"]
        stages = dict(source=dict(**origin, accepted=True, sha256=conversion["source_sha256"]),
                      native=dict(ok=True, sha256=digest), independent=dict(ok=True, sha256=digest),
                      geometry=dict(accepted=True, left=dict(valid=True, sha256=digest),
                                    right=dict(valid=True, sha256=digest)))
        data = dict(conversion, source=str(self.source), step=str(step), report=str(report),
                    stages=stages, selected_stage="native")
        report.write_text(json.dumps(data), encoding="utf-8")
        conversion.update(origin, report=report.name, report_sha256=hashlib.sha256(report.read_bytes()).hexdigest())
        with patch("project.import_part", return_value=(step, conversion)):
            result = project.step(self.root, self.source.name, "professional", None, None, assist=True)
            self.assertEqual(result["conversion"], conversion)
            self.assertIn("conversion warning", result["warnings"])
            self.assertTrue(result["manual_review_required"])
            job = result["job"]
            self.assertEqual(inspect_job(self.root, job, "dimensions")["conversion"], conversion)
            for file in (step, self.source, report):
                saved = file.read_bytes()
                file.write_bytes(saved + b"x")
                with self.assertRaisesRegex(ValueError, "已变更"):
                    inspect_job(self.root, job)
                file.write_bytes(saved)
            self.source.write_bytes(b"new revision")
            with self.assertRaisesRegex(ValueError, "已变更"):
                project.step(self.root, self.source.name, "professional", None, None)
            self.assertEqual(list((self.root / "output").iterdir()), [self.root / job])

    @unittest.skipUnless((ROOT / "scripts/build_packages.py").exists(), "source tree only")
    def test_professional_files_are_absent_from_quote(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import build_packages as builder
        finally:
            sys.path.pop(0)
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
        quote = builder.package_files("quote", tracked)
        pro = builder.package_files("professional", tracked)
        private = {n for n in tracked if n.startswith("extras/sldprt/")} | {"专业三视图/SLDPRT.md"}
        self.assertFalse(private.intersection(quote))
        self.assertFalse(private.difference(pro))
        self.assertEqual(pro["mcp/cad-three-view/requirements-cli.txt"], quote["mcp/cad-three-view/requirements-cli.txt"])
        tracked.remove("extras/sldprt/sldprt_vendor/solidworks-converters/src/step/export.js")
        with self.assertRaisesRegex(ValueError, "清单不一致"):
            builder.package_files("professional", tracked)
        self.assertEqual(quote, builder.package_files("quote", tracked))


if __name__ == "__main__":
    unittest.main()
