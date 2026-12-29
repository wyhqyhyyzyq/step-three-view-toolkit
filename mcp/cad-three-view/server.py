"""Local stdio MCP for first-angle STEP drawings. All paths are workspace-relative."""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

server = FastMCP("cad-three-view", instructions=(
    "优先调用 cad_auto_three_view，仅需 source。先读 draft_state、gap_count 和 next_action，再查 review.json。"
    "手动流程先用 cad_project_step 生成第一角三视底图，用 cad_projection_edges 读取可见边句柄。"
    "需要标注时按实际设计选择几何引用，用 cad_dimension_projection 生成新的图纸。"
    "cad_render_sheet 可单独渲染已排版的毫米 DXF。输入、输出均在当前工程目录内。"))
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
WORKSPACE = Path.cwd()
ENGINE = Path(__file__).resolve().parent / "engine"
LIBS: list[str] = []
View = Literal["front", "top", "left"]
PointKind = Literal["start", "end", "center"]
Pair = tuple[float, float]
Vector = tuple[float, float, float]


class GearSpec(BaseModel):
    """用户已确认的直齿圆柱齿轮设计数据。省略缺少依据的值。"""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    kind: Literal["external", "internal"] | None = None
    teeth: int | None = Field(default=None, ge=6)
    module_mm: float | None = Field(default=None, gt=0)
    pitch_diameter_mm: float | None = Field(default=None, gt=0)
    pressure_angle_deg: float | None = Field(default=None, gt=0, lt=90)
    profile_shift: float | None = None


class Dimension(BaseModel):
    """Use a visible DXF handle from the chosen view and a label position in A3 paper mm."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    view: View
    kind: Literal["horizontal", "vertical", "diameter", "radius", "angular"]
    edge_a: str
    point_a: PointKind | None = None
    edge_b: str | None = None
    point_b: PointKind | None = None
    text_at_mm: Pair | None = Field(default=None, description="可选。线性尺寸数字的纸面中心，单位 mm，用于短尺寸避让。")
    paper_at_mm: Pair = Field(description="尺寸线/直径引出位置，从 A3 纸张左下角计。")


def workspace_path(value: str) -> Path:
    path = (WORKSPACE / value).resolve()
    if not path.is_relative_to(WORKSPACE):
        raise ValueError("路径超出本次连接的工程目录。")
    return path


def projection_dir(value: str) -> Path:
    path = workspace_path(value)
    if path.parent != (WORKSPACE / "output").resolve() or not path.name.startswith("projection-"):
        raise ValueError("请提供 cad_project_step 返回的 job 路径。")
    for name in ("geometry.json", "sheet_data.json", "sheet.dxf"):
        f = (path / name).resolve()
        if not f.is_relative_to(path) or not f.is_file():
            raise ValueError("投影任务缺少文件，请重新生成底图。")
    return path


def source_file(value: str, extensions: set[str]) -> Path:
    path = workspace_path(value)
    if not path.is_file() or path.suffix.lower() not in extensions:
        raise ValueError(f"请选择工程目录内的 {', '.join(sorted(extensions))} 文件。")
    return path


def run_job(operation: str, request: dict) -> dict:
    outputs = workspace_path("output")
    outputs.mkdir(exist_ok=True)
    target = outputs / f"{operation}-{uuid4().hex[:12]}"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    if LIBS:
        env["PYTHONPATH"] = os.pathsep.join([*LIBS, *filter(None, [env.get("PYTHONPATH")])])
    with tempfile.TemporaryDirectory(dir=outputs, prefix=".cad-") as scratch:
        stage = Path(scratch) / "result"
        stage.mkdir()
        try:
            proc = subprocess.run(
                [sys.executable, "-B", str(ENGINE / "job.py"), operation, str(stage)],
                cwd=WORKSPACE, input=json.dumps(request, ensure_ascii=False), capture_output=True,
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
        info["job"] = target.relative_to(WORKSPACE).as_posix()
        info["files"] = {p.name: (Path(info["job"]) / p.name).as_posix()
                         for p in sorted(stage.iterdir()) if p.is_file()}
        (stage / "result.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        stage.rename(target)
    return info


def default_mode() -> str:
    skills = ENGINE.parents[2] / ".agents" / "skills"
    return "professional" if ((skills / "gbt-precision-drawing").is_dir() and
                              not (skills / "mechanical-quote-essentials").is_dir()) else "quote"


@server.tool(annotations=WRITE)
def cad_auto_three_view(
    source: str,
    mode: Literal["quote", "professional"] | None = None,
    front: Vector | None = None,
    right: Vector | None = None,
    gear: GearSpec | None = None,
) -> dict:
    """自动第一角审图稿。直齿圆柱齿轮可在 gear 中给出设计模数或分度圆直径。partial 有缺项，所有状态均需审图。"""
    path = source_file(source, {".step", ".stp"})
    if (front is None) != (right is None):
        raise ValueError("固定视向时请同时给出 front 和 right。")
    mode = mode or default_mode()
    if mode not in ("quote", "professional"):
        raise ValueError("请选择 quote 或 professional。")
    data = GearSpec.model_validate(gear).model_dump(exclude_none=True) if gear is not None else None
    return run_job("auto", {"source": str(path), "mode": mode, "front": front, "right": right, "gear": data})


@server.tool(annotations=WRITE)
def cad_project_step(source: str, front: Vector = (0, -1, 0), right: Vector = (1, 0, 0)) -> dict:
    """STEP/STP → 第一角 1:1 DXF、A3 三视图 PDF/PNG、体积及边句柄。front 指向主视观察者，right 指向图上右方。"""
    path = source_file(source, {".step", ".stp"})
    return run_job("projection", {"source": str(path), "front": front, "right": right})


@server.tool(annotations=READ)
def cad_projection_edges(job: str, view: View, offset: Annotated[int, Field(ge=0)] = 0,
                         limit: Annotated[int, Field(ge=1, le=200)] = 50) -> dict:
    """读取一幅视图的可见投影边，返回句柄、视图局部毫米坐标及其纸面变换。用句柄选择标注对象。"""
    path = projection_dir(job)
    geometry = json.loads((path / "geometry.json").read_text(encoding="utf-8"))
    placement = json.loads((path / "sheet_data.json").read_text(encoding="utf-8"))
    curves = geometry["views"][view]["visible"]
    result = []
    for curve in curves[offset:offset + limit]:
        one = {k: v for k, v in curve.items() if k != "points"}
        if "points" in curve:
            one.update(start=curve["points"][0], end=curve["points"][-1])
        result.append(one)
    stop = offset + len(result)
    return {"view": view, "total": len(curves), "next_offset": stop if stop < len(curves) else None,
            "paper_mm_per_model_mm": placement["scale"],
            "paper_origin_mm": placement["view_origins_paper_mm"][view], "edges": result}


@server.tool(annotations=WRITE)
def cad_dimension_projection(job: str, dimensions: Annotated[list[Dimension], Field(min_length=1)]) -> dict:
    """在指定底图的可见边上建立可编辑 DXF 尺寸，回读测量值和句柄并输出 PDF、PNG、核查记录。"""
    path = projection_dir(job)
    return run_job("dimensioned", {"base": str(path), "dimensions": [d.model_dump() for d in dimensions]})


@server.tool(annotations=WRITE)
def cad_render_sheet(source: str, paper_mm: Pair, scale: Annotated[float, Field(gt=0, allow_inf_nan=False)],
                     frame_mm: tuple[float, float, float, float], origin_model_mm: Pair = (0, 0)) -> dict:
    """固定比例渲染毫米 DXF。paper_mm 是宽、高，frame_mm 是纸面内框左、下、右、上边界。"""
    path = source_file(source, {".dxf"})
    return run_job("render", {"source": str(path), "paper": paper_mm, "scale": scale,
                              "frame": frame_mm, "origin": origin_model_mm})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="本地 STEP 第一角三视图 MCP")
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--python-libs", action="append", default=[], type=Path,
                        help="已安装的几何库目录，仅传给独立工作进程；可重复。")
    options = parser.parse_args()
    WORKSPACE = options.workspace.resolve(strict=True)
    if not WORKSPACE.is_dir():
        parser.error("--workspace 必须指向目录。")
    LIBS = [str(p.resolve(strict=True)) for p in options.python_libs]
    logging.getLogger("mcp").setLevel(logging.WARNING)
    server.run(transport="stdio")
