"""One operation in a bounded, isolated Python process, using fixed scratch filenames."""
import json
import sys
from pathlib import Path


def execute(stage):
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    if stage == "source":
        from sldprt_source import inspect_source
        return inspect_source(Path("input.sldprt"))
    if stage == "independent":
        sys.path.insert(0, str(here / "sldprt_vendor/sldprt2step"))
        from sldprt2step import run_conversion
        return run_conversion("input.sldprt", "independent.step")
    if stage == "geometry":
        cad = here.parents[1] / "mcp/cad-three-view"
        sys.path.insert(0, str(cad))
        from check_requirements import installed, satisfied
        libs = sys.argv[2:]
        legacy = installed("cadquery-ocp")
        if ((legacy and (libs or installed("cadquery-ocp-novtk")))
                or not satisfied(cad / "requirements-cli.txt", legacy, libs)):
            raise ValueError("专业版 Python 几何依赖不完整、版本不符或存在混装。")
        sys.path[:0] = libs
        from sldprt_geometry import compare_steps, inspect_step
        left, right = Path("native.step"), Path("independent.step")
        if left.exists() and right.exists():
            return compare_steps(left, right)
        single = inspect_step(left if left.exists() else right)
        return {"accepted": False, "left" if left.exists() else "right": single,
                "warnings": single["warnings"] + ["仅单路 STEP 可供回读，缺少交叉核对。"]}
    raise ValueError("未知检查阶段。")


if __name__ == "__main__":
    if sys.stdin.buffer.read(1) != b"1":
        sys.exit(1)
    stage = sys.argv[1]
    if stage not in {"source", "independent", "geometry"}:
        sys.exit(1)
    try:
        data = execute(stage)
    except Exception as exc:
        data = {"error": f"{type(exc).__name__} {str(exc)[:500]}"}
    with open(stage + ".json", "x", encoding="utf-8") as stream:
        json.dump(data, stream, allow_nan=False, ensure_ascii=False)
