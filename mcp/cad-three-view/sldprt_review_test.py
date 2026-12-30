"""Check SLDPRT provenance on real jobs using both public review entry points."""
import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from project import step
from review import inspect_job

HERE = Path(__file__).resolve().parent
CASES = os.environ.get("SLDPRT_CASES")


@unittest.skipUnless(CASES and (HERE.parents[1] / "extras/sldprt").is_dir(), "requires professional + SLDPRT_CASES")
class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        src = next(p for p in Path(CASES).iterdir() if p.name.lower() == "ftc11.sldprt")
        shutil.copyfile(src, cls.root / src.name)
        result = step(cls.root, src.name, "professional", None, None)
        cls.job = result["job"]
        cls.conversion = result["conversion"]
        cls.result_path = cls.root / cls.job / "result.json"
        cls.review_path = cls.root / cls.job / "review.json"
        # A direct run on the exact same imported file is still an ordinary STEP job.
        cls.direct = step(cls.root, cls.conversion["step"], "professional", None, None)["job"]

    def setUp(self):
        self.result = self.result_path.read_bytes()
        self.review = self.review_path.read_bytes()
        self.addCleanup(self.result_path.write_bytes, self.result)
        self.addCleanup(self.review_path.write_bytes, self.review)

    def corrupt(self, case):
        result, report = json.loads(self.result), json.loads(self.review)
        if case == "missing_result":
            del result["conversion"]
        elif case == "missing_review":
            del report["conversion"]
        elif case == "missing_review_hash":
            del result["review_sha256"]
        elif case == "mismatched":
            result["conversion"]["step_sha256"] = "0" * 64
        else:
            for record in (result, report):
                if case == "missing_both":
                    del record["conversion"]
                elif case == "wrong_step_name":
                    record["source"] = "different.step"
                elif case == "wrong_configuration":
                    record["conversion"]["configurations"][0]["name"] = "wrong"
                elif case == "renamed_source":
                    shutil.copyfile(self.root / self.conversion["source"], self.root / "other.sldprt")
                    record["conversion"]["source"] = "other.sldprt"
                else:
                    del record["conversion"][case]
        # Recompute the integrity hash when editing both records. The remaining
        # provenance checks must catch a disagreement with the import itself.
        if report != json.loads(self.review):
            self.review_path.write_text(json.dumps(report), encoding="utf-8")
            result["review_sha256"] = hashlib.sha256(self.review_path.read_bytes()).hexdigest()
        else:
            self.review_path.write_bytes(self.review)
        self.result_path.write_text(json.dumps(result), encoding="utf-8")

    def test_missing_and_inconsistent_records(self):
        for case in ("missing_result", "missing_review", "missing_both", "missing_review_hash", "mismatched",
                     "wrong_step_name", "wrong_configuration", "renamed_source", *self.conversion):
            self.corrupt(case)
            for feature in (None, "dimensions"):
                with self.subTest(case=case, feature=feature), self.assertRaises(ValueError):
                    inspect_job(self.root, self.job, feature)

    def test_changed_verification_even_if_hashes_are_recalculated(self):
        path = self.root / self.conversion["report"]
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        for key in ("geometry", "independent", "native", "source"):
            data = json.loads(original)
            del data["stages"][key]
            path.write_text(json.dumps(data), encoding="utf-8")
            result, review = json.loads(self.result), json.loads(self.review)
            for record in (result, review):
                record["conversion"]["report_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            self.review_path.write_text(json.dumps(review), encoding="utf-8")
            result["review_sha256"] = hashlib.sha256(self.review_path.read_bytes()).hexdigest()
            self.result_path.write_text(json.dumps(result), encoding="utf-8")
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect_job(self.root, self.job)

    @unittest.skipUnless(find_spec("mcp"), "requires the optional MCP runtime")
    def test_cli_and_stdio(self):
        asyncio.run(self.check_clients())

    async def check_clients(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        def args(script):
            return ["-B", "-X", "utf8", str(HERE / script), "--workspace", str(self.root)]

        server = StdioServerParameters(command=sys.executable, args=args("server.py"))
        async with stdio_client(server) as streams, ClientSession(*streams) as session:
            await session.initialize()
            for case in ("direct", "imported", "missing_result", "missing_review", "missing_both",
                         "wrong_configuration", "renamed_source", "mismatched", "damaged_report", "damaged_source"):
                job = self.direct if case == "direct" else self.job
                invalid = case not in ("direct", "imported")
                if case.startswith("damaged_"):
                    self.result_path.write_bytes(self.result)
                    self.review_path.write_bytes(self.review)
                    path = self.root / self.conversion[case.removeprefix("damaged_")]
                    content = path.read_bytes()
                    self.addCleanup(path.write_bytes, content)
                    path.write_bytes(content + b" ")
                elif invalid:
                    self.corrupt(case)
                for feature in (None, "dimensions"):
                    cmd = [sys.executable, *args("project.py"), job, "--review"]
                    if feature:
                        cmd += ["--feature", feature]
                    cli = subprocess.run(cmd, capture_output=True, timeout=30,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    mcp = await session.call_tool("cad_review_features", {"job": job, "feature": feature})
                    with self.subTest(case=case, feature=feature):
                        self.assertEqual(cli.returncode, 2 if invalid else 0, cli.stderr)
                        self.assertEqual(mcp.isError, invalid)
                        if not invalid:
                            data = json.loads(cli.stdout)
                            self.assertEqual(data, json.loads(mcp.content[0].text))
                            if case == "direct":
                                self.assertNotIn("conversion", data)
                            else:
                                self.assertEqual(data["conversion"], self.conversion)
                if case.startswith("damaged_"):
                    path.write_bytes(content)


if __name__ == "__main__":
    unittest.main()
