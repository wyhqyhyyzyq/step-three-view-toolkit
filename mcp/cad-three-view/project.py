"""Run the projection or automatic workflow locally without an MCP client."""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

ENGINE = Path(__file__).resolve().parent / "engine"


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


def run_job(workspace: Path, operation: str, request: dict, libs=()) -> dict:
    outputs = workspace_path(workspace, "output")
    outputs.mkdir(exist_ok=True)
    target = outputs / f"{operation}-{uuid4().hex[:12]}"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    if libs:
        env["PYTHONPATH"] = os.pathsep.join([*libs, *filter(None, [env.get("PYTHONPATH")])])
    with tempfile.TemporaryDirectory(dir=outputs, prefix=".cad-") as scratch:
        stage = Path(scratch) / "result"
        stage.mkdir()
        try:
            proc = subprocess.run(
                [sys.executable, "-B", str(ENGINE / "job.py"), operation, str(stage)],
                cwd=workspace, input=json.dumps(request, ensure_ascii=False), capture_output=True,
                text=True, encoding="utf-8", errors="replace", env=env, timeout=600, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("几何任务超时，本次结果未发布。") from exc
        if proc.returncode:
            lines = (proc.stderr or proc.stdout).strip().splitlines()
            raise ValueError(lines[-1] if lines else f"几何进程退出码 {proc.returncode}")
        info = json.loads((stage / "result.json").read_text(encoding="utf-8"))
        if operation == "auto":
            required = ("sheet.dxf", "sheet.pdf", "sheet.png", "dimensions.json", "review.json")
            if not all((stage / name).is_file() and (stage / name).stat().st_size for name in required):
                raise ValueError("自动任务文件不完整，本次结果未发布。")
        info["job"] = target.relative_to(workspace).as_posix()
        info["files"] = {p.name: (Path(info["job"]) / p.name).as_posix()
                         for p in sorted(stage.iterdir()) if p.is_file()}
        (stage / "result.json").write_text(
            json.dumps(info, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        stage.rename(target)
    return info


def default_mode() -> str:
    skills = ENGINE.parents[2] / ".agents" / "skills"
    return "professional" if ((skills / "gbt-precision-drawing").is_dir() and
                              not (skills / "mechanical-quote-essentials").is_dir()) else "quote"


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


def step(workspace: Path, source: str, mode, front, right, libs=(), *, gear=None) -> dict:
    path = source_file(workspace, source, {".step", ".stp"})
    if mode is None:
        return run_job(workspace, "projection", {
            "source": str(path), "front": front or (0, -1, 0), "right": right or (1, 0, 0)
        }, libs)
    if (front is None) != (right is None):
        raise ValueError("固定视向时请同时给出 front 和 right。")
    if mode not in ("quote", "professional"):
        raise ValueError("请选择 quote 或 professional。")
    return run_job(workspace, "auto", {"source": str(path), "mode": mode, "front": front, "right": right, "gear": gear}, libs)


def main():
    parser = argparse.ArgumentParser(description="从工作区内的 STEP/STP 生成第一角 A3 三视底图或自动标注稿")
    parser.add_argument("source", help="相对工作区的 STEP/STP 路径")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--auto", nargs="?", choices=["quote", "professional"], const=default_mode(),
                        help="自动选视向、选尺寸和排版，省略模式时采用本包默认用途")
    parser.add_argument("--front", nargs=3, type=float)
    parser.add_argument("--right", nargs=3, type=float)
    parser.add_argument("--gear", help="工作区内直齿圆柱齿轮设计数据 JSON 路径，与 --auto 合用")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("--workspace 必须指向已有目录。")
    try:
        if args.gear and not args.auto:
            parser.error("--gear 仅适用于 --auto。")
        root = args.workspace.resolve()
        data = None
        if args.gear:
            spec = source_file(root, args.gear, {".json"})
            data = json.loads(spec.read_text(encoding="utf-8-sig"))
            validate_gear(data)
        result = step(root, args.source, args.auto, args.front, args.right, gear=data)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
