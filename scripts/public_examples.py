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


# v3.0.0 dimensions stay pinned. The new check exposes a separate finding per
# pair in those drawings, including 1 on CTC04 and 3 on FTC09 supplements.
LEADER_PAIRS = {
    "CTC01": 3, "CTC02": 12, "CTC03": 4, "CTC04": 27, "CTC05": 1,
    "FTC06": 1, "FTC07": 4, "FTC08": 11, "FTC09": 10, "FTC10": 3,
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
    pairs = LEADER_PAIRS.get(name, 0)
    counts["gap_count"] += pairs
    clearance = "not_applicable" if case["state"] == "projection_only" else "passed"
    extra = job / "supplement_dimensions.json"
    extra_sha = hashlib.sha256(extra.read_bytes()).hexdigest() if extra.is_file() else None
    matches = (
        report["solid_count"] == case["solids"]
        and all(report[key] == value for key, value in counts.items())
        and report["leader_crossing_count"] == len(report["leader_crossings"]) == pairs
        and report["dxf_dimension_clearance_check"] == ("review_required" if pairs else clearance)
        and report["source_sha256"] == case["files"]["stp"][1]
        and (case["solids"] > 1 or set(report["engines"]) == {"quiddity", "draftwright"})
        and all(v["ok"] for v in report["engines"].values())
        and extra_sha == expected["extra_sha256"]
        and report["manual_review_required"]
        and report["status"] == "review_required"
        and report["draft_state"] == case["state"]
        and hashlib.sha256((job / "dimensions.json").read_bytes()).hexdigest() == expected["dimension_sha256"]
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
