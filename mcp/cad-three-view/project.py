"""Run the projection or automatic workflow locally without an MCP client."""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from review import CHECKS, brief, inspect_job, load_auto, verify_conversion

ENGINE = Path(__file__).resolve().parent / "engine"
# One wall-clock budget covers conversion, drawing and publication. Reserve
# 50 s for cancellation cleanup and transport before the client gives up.
JOB_TIMEOUT = 600
MCP_TIMEOUT = JOB_TIMEOUT + 50


def workspace_path(workspace: Path, value: str) -> Path:
    path = (workspace / value).resolve()
    if not path.is_relative_to(workspace):
        raise ValueError("路径超出本次连接的工程目录。")
    return path


def source_file(workspace: Path, value: str, extensions: set[str]) -> Path:
    path = workspace_path(workspace, value)
    if not path.is_file() or path.suffix.lower() not in extensions:
        raise ValueError(f"请选择工程目录内的 {', '.join(sorted(extensions))} 文件。")
    return path


def run_job(workspace: Path, operation: str, request: dict, libs=(), *, conversion=None, job=None) -> dict:
    outputs = workspace_path(workspace, "output")
    outputs.mkdir(exist_ok=True)
    target = outputs / f"{operation}-{uuid4().hex[:12]}"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    if libs:
        env["PYTHONPATH"] = os.pathsep.join([*libs, *filter(None, [env.get("PYTHONPATH")])])
    temporary = job.scratch if job else tempfile.TemporaryDirectory
    with temporary(dir=outputs, prefix=".cad-") as scratch:
        stage = Path(scratch) / "result"
        stage.mkdir()
        cmd = [sys.executable, "-B", str(ENGINE / "job.py"), operation, str(stage)]
        data = json.dumps(request, ensure_ascii=False)
        try:
            if job:
                proc = job.draw(cmd, workspace, env, data, JOB_TIMEOUT, scratch)
            else:
                proc = subprocess.run(
                    cmd, cwd=workspace, input=data, capture_output=True, text=True, encoding="utf-8",
                    errors="replace", env=env, timeout=JOB_TIMEOUT, check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("几何任务超时，本次结果未发布。") from exc
        if proc.returncode:
            conflict = stage / "layout_conflicts.json"
            if job and conflict.is_file():
                job.checkpoint()
                evidence = outputs / f"layout-{target.name}.json"
                conflict.rename(evidence)
                raise ValueError(f"SLDPRT 标注冲突未消除，本次图纸未发布。核查记录 {evidence}")
            lines = (proc.stderr or proc.stdout).strip().splitlines()
            raise ValueError(lines[-1] if lines else f"几何进程退出码 {proc.returncode}")
        info = json.loads((stage / "result.json").read_text(encoding="utf-8"))
        if operation in ("auto", "section"):
            pages = ["sheet"] if operation == "auto" else ["detail"]
            if operation == "auto":
                if info["supplement_section_count"]:
                    pages.append("supplement")
                if info.get("detail_section_count"):
                    pages.append("detail")
                if info.get("focus_dimension_count"):
                    pages.append("focus")
                count = info["dimension_count"] + sum(info[f"{p}_dimension_count"] for p in pages[1:])
                if len(pages) != info["sheet_count"] or count != info["total_dimension_count"]:
                    raise ValueError("图页或跨页实绘尺寸计数不一致。")
            required = {"review.json"}
            for page in pages:
                required.update(f"{page}.{ext}" for ext in ("dxf", "pdf", "png"))
                required.add("dimensions.json" if page == "sheet" else f"{page}_dimensions.json")
            if not all((stage / name).is_file() and (stage / name).stat().st_size for name in required):
                raise ValueError("自动任务文件不完整，本次结果未发布。")
            review_file = stage / "review.json"
            if conversion is not None:
                report = json.loads(review_file.read_bytes())
                info["conversion"] = report["conversion"] = conversion
                info["warnings"] = report["warnings"] = [*info["warnings"], *conversion["warnings"]]
                review_file.write_text(json.dumps(report, ensure_ascii=False, indent="\t", allow_nan=False),
                                       encoding="utf-8", newline="\n")
            info["review_sha256"] = hashlib.sha256(review_file.read_bytes()).hexdigest()
            if operation == "section":
                load_auto(workspace, request["job"])
        info["job"] = target.relative_to(workspace).as_posix()
        info["files"] = {p.name: (Path(info["job"]) / p.name).as_posix()
                         for p in sorted(stage.iterdir()) if p.is_file()}
        (stage / "result.json").write_text(
            json.dumps(info, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        # A Windows scanner can briefly hold the just-closed directory. Never rerun
        # the geometry worker, overwrite a previous job or publish a partial tree.
        if job:
            job.publish()
        for delay in (0.05, 0.15, 0.4, None):
            if conversion is not None:
                verify_conversion(workspace, conversion, info["source_sha256"])
            if job:
                job.checkpoint()
            try:
                stage.rename(target)
                if job:
                    job.drawing = target
                    job.checkpoint()
                break
            except PermissionError as exc:
                if delay is None or getattr(exc, "winerror", None) not in (5, 32) or target.exists():
                    raise
                time.sleep(delay)
    return info


def default_mode() -> str:
    skills = ENGINE.parents[2] / ".agents" / "skills"
    return "professional" if ((skills / "gbt-precision-drawing").is_dir() and
                              not (skills / "mechanical-quote-essentials").is_dir()) else "quote"


def part_job(checkpoint):
    """Load the optional importer from this toolkit only, never from the input workspace."""
    import importlib.util

    script = ENGINE.parents[2] / "extras/sldprt/sldprt_import.py"
    if not script.is_file() or script.resolve() != script:
        raise ValueError("缺少专业版 SLDPRT 转换器，请核对安装包。")
    spec = importlib.util.spec_from_file_location("sldprt_import", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PartJob(checkpoint)


def import_part(workspace: Path, source: Path, libs, *, job):
    folder = workspace_path(workspace, "output") / f"import-{uuid4().hex[:12]}"
    path, data = job.convert(source, folder, libs)
    published = folder / "conversion"
    report = path.with_name("report.json")
    if (data.get("accepted") is not True or source != Path(data["source"])
            or path != folder / ".pending/part.step"
            or published / path.name != Path(data["step"]) or published / report.name != Path(data["report"])
            or any(p.resolve() != p or not p.is_relative_to(folder) for p in (path, report))):
        raise ValueError("转换结果不属于本次任务。")
    raw = report.read_bytes()
    if json.loads(raw) != data:
        raise ValueError("转换报告与本次结果不一致。")
    origin = data["stages"]["source"]
    conversion = {
        "source": source.relative_to(workspace).as_posix(), "source_sha256": data["source_sha256"],
        "step": Path(data["step"]).relative_to(workspace).as_posix(), "step_sha256": data["step_sha256"],
        "report": Path(data["report"]).relative_to(workspace).as_posix(),
        "report_sha256": hashlib.sha256(raw).hexdigest(),
        "configurations": origin["configurations"], "xt_length_unit": origin["xt_length_unit"],
        "accepted": True, "warnings": data["warnings"], "review_required": True,
        "manual_review_required": True, "status": "review_required",
    }
    verify_conversion(workspace, conversion, data["step_sha256"], pending=path.parent)
    return path, conversion


def validate_gear(data):
    # Match the optional MCP GearSpec without importing the server into the CLI.
    numbers = {"profile_shift", "pressure_angle_deg", "pitch_diameter_mm", "module_mm"}
    if not isinstance(data, dict) or set(data) - numbers - {"kind", "teeth"}:
        raise ValueError("请提供直齿圆柱齿轮参数对象，核对字段名称。")
    if data.get("kind") not in (None, "internal", "external"):
        raise ValueError("齿轮类型必须为 internal 或 external。")
    teeth = data.get("teeth")
    if teeth is not None and (type(teeth) is not int or teeth < 6):
        raise ValueError("齿数必须是至少为 6 的整数。")
    for name in numbers:
        value = data.get(name)
        if value is None:
            data.pop(name, None)
            continue
        if (type(value) not in (int, float) or not math.isfinite(value)
                or (name != "profile_shift" and value <= 0)
                or (name == "pressure_angle_deg" and value >= 90)):
            raise ValueError(f"请核对齿轮参数 {name}。")
    for name in ("kind", "teeth"):
        if data.get(name) is None:
            data.pop(name, None)


def step(workspace: Path, source: str, mode, front, right, libs=(), *, gear=None, assist=False,
         checkpoint=lambda: None) -> dict:
    part = Path(source).suffix.lower() == ".sldprt"
    if part and (mode != "professional" or
                 not (ENGINE.parents[2] / ".agents/skills/gbt-precision-drawing/SKILL.md").is_file()):
        raise ValueError("SLDPRT 仅限专业版 --auto professional 自动出图。报价版请提供 STEP/STP。")
    path = source_file(workspace, source, {".sldprt"} if part else {".step", ".stp"})
    if mode is None:
        return run_job(workspace, "projection", {
            "source": str(path), "front": front or (0, -1, 0), "right": right or (1, 0, 0)
        }, libs)
    if (front is None) != (right is None):
        raise ValueError("固定视向时请同时给出 front 和 right。")
    if mode not in ("quote", "professional"):
        raise ValueError("请选择 quote 或 professional。")
    request = {"mode": mode, "front": front, "right": right, "gear": gear, "assist": assist}
    if part:
        deadline = time.monotonic() + JOB_TIMEOUT

        def check():
            checkpoint()
            if time.monotonic() >= deadline:
                raise ValueError("SLDPRT 转换和出图总时限已到，本次结果未发布。")

        job = part_job(check)
        try:
            path, conversion = import_part(workspace, path, libs, job=job)
            request.update(source=str(path), sldprt=True)
            result = run_job(workspace, "auto", request, libs, conversion=conversion, job=job)
            job.checkpoint()
        except BaseException:
            job.rollback()
            raise
    else:
        result = run_job(workspace, "auto", dict(request, source=str(path)), libs)
    return brief(result) if assist else result


def hole_section(workspace, source, job, hole, libs=()):
    path = source_file(workspace, source, {".step", ".stp"})
    base, report, _ = load_auto(workspace, job)
    if not report["engines"].get("quiddity", {}).get("ok") or hole not in report["unsectioned_holes"]:
        raise ValueError("请从本任务未过轴核实的孔中选择一个编号。")
    return run_job(workspace, "section", {
        "base": str(base), "source": str(path), "job": job, "hole": hole,
        "review_sha256": hashlib.sha256((base / "review.json").read_bytes()).hexdigest(),
    }, libs)


def main():
    parser = argparse.ArgumentParser(description="从工作区内的 STEP/STP 生成第一角 A3 三视底图或自动标注稿")
    parser.add_argument("source", help="相对工作区的 STEP/STP 路径。SLDPRT 仅限专业版 --auto professional")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--auto", nargs="?", choices=["quote", "professional"], const=default_mode(),
                        help="自动选视向、选尺寸和排版，省略模式时采用本包默认用途")
    parser.add_argument("--front", nargs=3, type=float)
    parser.add_argument("--right", nargs=3, type=float)
    parser.add_argument("--gear", help="工作区内直齿圆柱齿轮设计数据 JSON 路径，与 --auto 合用")
    parser.add_argument("--assist", action="store_true", help="自动补排、补过轴剖视，返回精简复核指引")
    parser.add_argument("--review", action="store_true", help="以自动任务目录为输入，只读查询核查记录")
    parser.add_argument("--feature", help="特征族、完整编号、dimensions、crossings、linear_crossings、arrows、outlines 或 gaps")
    parser.add_argument("--check", choices=CHECKS, help="按待核类型筛选")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--section-job", help="以同源 STEP 和已生成的自动任务补出独立过轴附图")
    parser.add_argument("--hole", help="指定未过轴核实的孔号，例如 holes/2")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("--workspace 必须指向已有目录。")
    try:
        root = args.workspace.resolve()
        if args.review and args.section_job:
            parser.error("--review 和 --section-job 不可合用。")
        if not args.review and (args.feature or args.check or args.offset or args.limit != 10):
            parser.error("特征、待核类型和分页参数仅适用于 --review。")
        if bool(args.section_job) != bool(args.hole):
            parser.error("--section-job 与 --hole 需同时指定。")
        if args.review or args.section_job:
            if any((args.auto, args.assist, args.front, args.right, args.gear)):
                parser.error("查询和补剖使用已有任务，不能重新指定出图参数。")
            if args.review:
                result = inspect_job(root, args.source, args.feature, args.offset, args.limit, args.check)
            else:
                result = hole_section(root, args.source, args.section_job, args.hole)
            print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
            return
        if args.assist and not args.auto:
            args.auto = default_mode()
        if args.gear and not args.auto:
            parser.error("--gear 仅适用于 --auto。")
        data = None
        if args.gear:
            spec = source_file(root, args.gear, {".json"})
            data = json.loads(spec.read_text(encoding="utf-8-sig"))
            validate_gear(data)
        result = step(root, args.source, args.auto, args.front, args.right, gear=data, assist=args.assist)
    except ValueError as exc:
        parser.error(str(exc))
    if args.assist:
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
