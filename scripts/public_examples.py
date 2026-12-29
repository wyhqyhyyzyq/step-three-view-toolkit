"""Opt-in reproduction of the public STEP fixtures. Ordinary drawings never call this."""

import argparse
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "docs/verification.json").read_text(encoding="utf-8"))["public_cases"]
SECTIONS = json.loads((ROOT / "docs/section-preview/verification.json").read_text(encoding="utf-8"))[
    "public_cases"
]


# Keep the historical v3.0.0 measurements and source hashes intact. Pin
# regenerated placements separately after comparing each feature and its witnesses.
# Leader pairs (including extension lines), arrow pairs, dimension/outline pairs.
OBSTRUCTIONS = {
    "CTC01": (2, 2, 1),
    "CTC02": (8, 10, 13),
    "CTC03": (3, 1, 1),
    "CTC04": (11, 4, 16),
    "CTC05": (0, 1, 1),
    "D904": (0, 2, 0),
    "D905": (0, 0, 1),
    "D906": (0, 2, 0),
    "D907": (0, 0, 1),
    "D908": (0, 2, 0),
    "FTC08": (4, 0, 1),
    "FTC09": (4, 0, 0),
    "FTC10": (0, 0, 3),
}
RELAID_MAIN = {
    "CTC01": "0a31a210c94230bf26f62ef411f409905a0f1b9fc81aefdbfddc7181a296e6e3",
    "CTC02": "bea16f362fe458d0f0797e27604d5662fb9c705a6f29250c0335d5329a11e1ee",
    "CTC03": "c6ae216d05547ee8010de1be7c9579ff0f715af5a3e5855274fafbda43e1b3a1",
    "CTC04": "e7f32831d000c32fce8093cf3e7e2c771855a9bc05f888850805eb7048ec94d6",
    "CTC05": "9de6fe3886c3cb591bbea4814a2da24d0b95b4f286070ef765968d6178158c1a",
    "D906": "929b0be0899dc2669402e910748c17c09c9fd81b657ce8c783e1dfb356289337",
    "D908": "de603cc24ca130dea8af72223ddb10e9f3a7fa43e1554eeb84922058905b382c",
    "FTC06": "86ae54ec1c104d43729dfd5da45e30a0247d3f2398d1b77a6e70be72d6121600",
    "FTC07": "f24c636fe67bee782be4b9ba0d3b00e7cf00a752866731680543e5735d020d43",
    "FTC08": "04c6d493fe9a628f47b8d1f869ba5becdc10d556e8ea6115037a447797e4f1f7",
    "FTC09": "43636658ee38ce62db1af0a0a46b814b9b5e11820b4700e142d0fd14343ca6c7",
    "FTC10": "7826d692a6edd6fd00faa5a000dd4b333d44195dfa9e88914bce0f6013678b2e",
}
# Main count, supplement count, supplement SHA-256.
RELAID_SUPPLEMENT = {
    "CTC02": (44, 18, "21d46cf31ba94932fe0c2327edd0811f38ee5483d43298e23bdb6d2ee6390b34"),
    "CTC04": (49, 7, "449c7d1b2f86006709223d691f6f4f7c81de1338fce1545819ce9cd9d60f3188"),
    "D906": (24, 2, "edee14137fbf717bcda1373f240f8ca5433948bf20385311865156b1d24d8289"),
    "D908": (24, 2, "4dd2fbe87a92b7e123988f37a1fe58e0895bb0c0bfd7a78893814395e23578f6"),
    "FTC07": (18, 4, "b73a6f8a4618071c5cf5a6277463dfe5da5cfd845e88c53d1319c4cc349d027e"),
    "FTC09": (40, 17, "928cdc144dd9b37e220e998daae4dc528369c2bad50b658dd33534c5dd26b8b5"),
}
# Transferred count, enlarged view SHA-256. These are not recovered omissions.
RELAID_FOCUS = {
    "FTC06": (2, "d81890231b0b1b1d0312e3830ac877a0fc95fbb7a4970811479e33c24abfa2c6"),
}


def checked(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("样件与记录的 SHA-256 不一致，请检查上游版本。")
    return data


def prepare(name, folder, downloads, inputs):
    case = CASES[name]
    if not inputs:
        url = case["source"]
        if url not in downloads:
            request = Request(
                url,
                headers={
                    "User-Agent": "STEP-Three-View-Toolkit/3.0.0 (+https://github.com/wyhqyhyyzyq/step-three-view-toolkit)",
                    "Accept": "application/zip,application/octet-stream,*/*",
                },
            )
            with urlopen(request, timeout=90) as response:
                downloads[url] = checked(
                    response.read(16_000_001), case.get("archive_sha256", case["files"]["stp"][1])
                )
    for ext, (entry, digest) in case["files"].items():
        target = folder / f"{name}.{ext}"
        if inputs:
            raw = (inputs / target.name).read_bytes()
        elif "archive_sha256" in case:
            with ZipFile(io.BytesIO(downloads[url])) as archive:
                raw = archive.read(entry)
        else:
            raw = downloads[url]
        target.write_bytes(checked(raw, digest))


def run(name, root):
    cmd = ROOT / "mcp/cad-three-view/project.py"
    out = subprocess.check_output(
        [
            sys.executable,
            "-X",
            "utf8",
            "-B",
            cmd,
            f"input/{name}.stp",
            "--workspace",
            root,
            "--auto",
            "professional",
        ]
    )
    job = root / json.loads(out)["job"]
    report = json.loads((job / "review.json").read_text(encoding="utf-8"))
    case = CASES[name]
    expected = SECTIONS[name]
    counts = expected["counts"].copy()
    pairs, arrows, outlines = OBSTRUCTIONS.get(name, (0, 0, 0))
    counts["gap_count"] += pairs + arrows + outlines
    extra_digest = expected["extra_sha256"]
    if name in RELAID_SUPPLEMENT:
        counts["dimension_count"], counts["supplement_dimension_count"], extra_digest = RELAID_SUPPLEMENT[name]
    if name == "FTC09":  # The formerly unplaced slot width is now measured on the supplement.
        counts["unplaced_count"] = 0
        counts["gap_count"] -= 1
    moved, focus_digest = RELAID_FOCUS.get(name, (0, None))
    counts["dimension_count"] -= moved
    focus = job / "focus_dimensions.json"
    focus_sha = hashlib.sha256(focus.read_bytes()).hexdigest() if focus.is_file() else None
    clearance = "not_applicable" if case["state"] == "projection_only" else "passed"
    extra = job / "supplement_dimensions.json"
    extra_sha = hashlib.sha256(extra.read_bytes()).hexdigest() if extra.is_file() else None
    matches = (
        report["solid_count"] == case["solids"]
        and all(report[key] == value for key, value in counts.items())
        and report["leader_crossing_count"] == len(report["leader_crossings"]) == pairs
        and report["linear_crossing_count"] == len(report["linear_crossings"]) == 0
        and report["arrow_obstruction_count"] == len(report["arrow_obstructions"]) == arrows
        and report["outline_obstruction_count"] == len(report["outline_obstructions"]) == outlines
        and report["gap_count"] == len(report["coverage_gaps"])
        and report["dxf_dimension_clearance_check"] == ("review_required" if pairs or arrows or outlines else clearance)
        and report.get("focus_dimension_count", 0) == len(report.get("moved_to_focus", [])) == moved
        and report["total_dimension_count"] == counts["dimension_count"] + counts["supplement_dimension_count"] + moved
        and report["sheet_count"] == 1 + int(bool(extra_digest)) + int(bool(focus_digest))
        and focus_sha == focus_digest
        and report["source_sha256"] == case["files"]["stp"][1]
        and (case["solids"] > 1 or set(report["engines"]) == {"quiddity", "draftwright"})
        and all(v["ok"] for v in report["engines"].values())
        and extra_sha == extra_digest
        and report["manual_review_required"]
        and report["status"] == "review_required"
        and report["draft_state"] == case["state"]
        and hashlib.sha256((job / "dimensions.json").read_bytes()).hexdigest()
        == RELAID_MAIN.get(name, expected["dimension_sha256"])
    )
    print(name, "一致" if matches else "有变化，请比较", report["draft_state"], job, flush=True)
    return matches


def main():
    parser = argparse.ArgumentParser(description="只下载指定公开样件，逐件跑专业模式。默认 FTC10。")
    parser.add_argument("--workspace", required=True, type=Path, help="本次新目录")
    parser.add_argument("--inputs", type=Path, help="本地已核对的样件目录，指定后不联网")
    parser.add_argument("--cases", nargs="+", choices=[*CASES, "all"], default=["FTC10"])
    args = parser.parse_args()
    names = CASES if "all" in args.cases else dict.fromkeys(args.cases)
    root = args.workspace.resolve()
    root.mkdir(parents=True, exist_ok=False)
    (root / "input").mkdir()
    downloads = {}
    for name in names:
        try:
            prepare(name, root / "input", downloads, args.inputs)
        except (OSError, ValueError) as exc:
            parser.error(f"{name} 的公开样件读取失败，请核对来源或用 --inputs 传入本地样件。{exc}")
    results = [run(name, root) for name in names]
    print(f"与记录一致 {sum(results)}/{len(results)}，仍需工程审图。")
    return int(not all(results))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"回测未通过。{exc}")
