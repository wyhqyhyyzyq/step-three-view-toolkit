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
# Keep the source manifest and previous release results unchanged.
EXPECTED = json.loads((ROOT / "docs/v3.0.2/verification.json").read_text(encoding="utf-8"))["public_cases"]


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
                    "User-Agent": "STEP-Three-View-Toolkit/3.0.2 (+https://github.com/wyhqyhyyzyq/step-three-view-toolkit)",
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
    return check_result(name, job)


def section_digest(job, report):
    """Check plotted section geometry as well as the dimensions that refer to it."""
    import ezdxf
    from ezdxf.lldxf.tagwriter import TagCollector

    evidence = []
    for sheet, page in (("sheet", report), ("supplement", report.get("supplement") or {})):
        cuts = page.get("sections", [])
        if not cuts:
            continue
        doc = ezdxf.readfile(job / f"{sheet}.dxf")
        for name in ("SECTION", "HATCH"):
            layer = doc.layers.get(name)
            if layer.is_off() or layer.is_frozen() or not layer.dxf.plot:
                return None
            evidence.append((sheet, name, layer.dxf.lineweight, layer.dxf.linetype))
        for cut in cuts:
            evidence.append((cut["id"], cut["kind"], cut["outline"], cut["rear_visible"], cut["hatches"]))
        for entity in doc.modelspace():
            if entity.dxf.layer in ("SECTION", "HATCH"):
                evidence.append([tuple(t) for t in TagCollector.dxftags(entity)])
    return hashlib.sha256(json.dumps(evidence, separators=(",", ":")).encode()).hexdigest()


def check_result(name, job):
    report = json.loads((job / "review.json").read_text(encoding="utf-8"))
    case = CASES[name]
    expected = EXPECTED[name]
    counts = expected["counts"]
    pairs, linear, arrows, outlines = expected["obstructions"]
    moved = expected["focus_dimension_count"]
    extra_digest = expected["extra_sha256"]
    focus_digest = expected["focus_sha256"]
    focus = job / "focus_dimensions.json"
    focus_sha = hashlib.sha256(focus.read_bytes()).hexdigest() if focus.is_file() else None
    clearance = "not_applicable" if case["state"] == "projection_only" else "passed"
    extra = job / "supplement_dimensions.json"
    extra_sha = hashlib.sha256(extra.read_bytes()).hexdigest() if extra.is_file() else None
    matches = (
        report["first_angle"]
        and section_digest(job, report) == expected["section_sha256"]
        and report["solid_count"] == case["solids"]
        and all(report[key] == value for key, value in counts.items())
        and report["leader_crossing_count"] == len(report["leader_crossings"]) == pairs
        and report["linear_crossing_count"] == len(report["linear_crossings"]) == linear
        and report["arrow_obstruction_count"] == len(report["arrow_obstructions"]) == arrows
        and report["outline_obstruction_count"] == len(report["outline_obstructions"]) == outlines
        and report["gap_count"] == len(report["coverage_gaps"])
        and report["dxf_dimension_clearance_check"] == ("review_required" if pairs or linear or arrows or outlines else clearance)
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
        == expected["dimension_sha256"]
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
