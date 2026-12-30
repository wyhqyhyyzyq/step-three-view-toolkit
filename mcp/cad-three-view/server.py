"""Local stdio MCP for first-angle STEP drawings. All paths are workspace-relative."""
from __future__ import annotations

import argparse
import json
import logging
from functools import partial
from pathlib import Path
from typing import Annotated, Literal

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from project import (
    JOB_TIMEOUT,
    default_mode,
    hole_section,
    run_job,
    source_file,
    step,
    workspace_path,
)
from pydantic import BaseModel, ConfigDict, Field
from review import inspect_job

server = FastMCP("cad-three-view", instructions=(
    "优先 cad_auto_three_view(source, assist=True) 自动补排和补剖。先看 draft_state、checks、next_action。"
    "用 cad_review_features 按编号核对尺寸和孔壁，缺剖可用 cad_hole_section。保留所有复核标记。"
    "手动流程先用 cad_project_step 生成第一角三视底图，用 cad_projection_edges 读取可见边句柄。"
    "需要标注时按实际设计选择几何引用，用 cad_dimension_projection 生成新的图纸。"
    "cad_render_sheet 可单独渲染已排版的毫米 DXF。输入、输出均在当前工程目录内。"))
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
WORKSPACE = Path.cwd()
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


def projection_dir(value: str) -> Path:
    path = workspace_path(WORKSPACE, value)
    if path.parent != (WORKSPACE / "output").resolve() or not path.name.startswith("projection-"):
        raise ValueError("请提供 cad_project_step 返回的 job 路径。")
    for name in ("geometry.json", "sheet_data.json", "sheet.dxf"):
        f = (path / name).resolve()
        if not f.is_relative_to(path) or not f.is_file():
            raise ValueError("投影任务缺少文件，请重新生成底图。")
    return path


@server.tool(annotations=WRITE)
async def cad_auto_three_view(
    source: str,
    mode: Literal["quote", "professional"] | None = None,
    front: Vector | None = None,
    right: Vector | None = None,
    gear: GearSpec | None = None,
    assist: bool = False,
) -> dict:
    """自动第一角审图稿。接受 STEP/STP。SLDPRT 仅限专业版 professional，先核对 conversion 报告。assist=True 自动补排、补过轴附图并只返回核查摘要。gear 仅用已确认参数。partial 有缺项，所有状态均需审图。"""
    data = GearSpec.model_validate(gear).model_dump(exclude_none=True) if gear is not None else None
    run = partial(step, WORKSPACE, source, mode or default_mode(), front, right, LIBS, gear=data, assist=assist)
    if Path(source).suffix.lower() != ".sldprt":
        return run()
    # Leave stdio free to dispatch notifications/cancelled. Never abandon
    # a thread that might still own a worker or publish files after cancellation.
    try:
        with anyio.fail_after(JOB_TIMEOUT):
            try:
                return await anyio.to_thread.run_sync(partial(run, checkpoint=anyio.from_thread.check_cancelled))
            finally:
                # The responder may have sent a cancellation while the worker
                # was unwinding. Never send a second error/result in that case.
                await anyio.lowlevel.checkpoint_if_cancelled()
    except TimeoutError as exc:
        raise ValueError("SLDPRT 转换和出图总时限已到，本次结果未发布。") from exc


@server.tool(annotations=READ)
def cad_review_features(
    job: str, feature: str | None = None,
    offset: Annotated[int, Field(ge=0)] = 0, limit: Annotated[int, Field(ge=1, le=50)] = 10,
    check: Literal["input", "layout", "section", "geometry", "design", "rounding", "other"] | None = None,
) -> dict:
    """只读自动任务。省略 feature 看汇总，填 holes、holes/2 等查实绘、复算及过轴证据，dimensions 查实绘，crossings 查引线交叉，linear_crossings 查线性尺寸线交叉，arrows 查尺寸间箭头遮挡，outlines 查轮廓穿入箭头，gaps 查原待核项。check 按 checks 分类。"""
    return inspect_job(WORKSPACE, job, feature, offset, limit, check)


@server.tool(annotations=WRITE)
def cad_hole_section(source: str, job: str, hole: str) -> dict:
    """给已有自动稿的未过轴孔（如 holes/2）单独补一张核查附图。需同源 STEP，程序选切面与比例，原图及状态不变。"""
    return hole_section(WORKSPACE, source, job, hole, LIBS)


@server.tool(annotations=WRITE)
def cad_project_step(source: str, front: Vector = (0, -1, 0), right: Vector = (1, 0, 0)) -> dict:
    """STEP/STP → 第一角 1:1 DXF、A3 三视图 PDF/PNG、体积及边句柄。front 指向主视观察者，right 指向图上右方。"""
    return step(WORKSPACE, source, None, front, right, LIBS)


@server.tool(annotations=READ)
def cad_projection_edges(job: str, view: View, offset: Annotated[int, Field(ge=0)] = 0,
                         limit: Annotated[int, Field(ge=1, le=200)] = 50,
                         edge_type: Literal["line", "circle", "arc", "polyline"] | None = None,
                         compact: bool = False) -> dict:
    """读取视图可见边、句柄、局部毫米坐标和纸面变换。edge_type 先筛选再分页。compact 按 columns[行首类型] 解读各行。"""
    path = projection_dir(job)
    geometry = json.loads((path / "geometry.json").read_text(encoding="utf-8"))
    placement = json.loads((path / "sheet_data.json").read_text(encoding="utf-8"))
    curves = geometry["views"][view]["visible"]
    if edge_type is not None:
        curves = [c for c in curves if c["type"] == edge_type]
    result = []
    for curve in curves[offset:offset + limit]:
        one = {k: v for k, v in curve.items() if k != "points"}
        if "points" in curve:
            one.update(start=curve["points"][0], end=curve["points"][-1])
        result.append(one)
    stop = offset + len(result)
    page = {"view": view, "total": len(curves), "next_offset": stop if stop < len(curves) else None,
            "paper_mm_per_model_mm": placement["scale"],
            "paper_origin_mm": placement["view_origins_paper_mm"][view], "edges": result}
    if compact:
        # Merged circles have an extra source_visible_arcs field. Keep its evidence.
        columns = {}
        for edge in result:
            keys = columns.setdefault(edge["type"], ["type", "dxf_handle"])
            keys.extend(key for key in edge if key not in keys)
        page["columns"] = columns
        page["edges"] = [[edge.get(k) for k in columns[edge["type"]]] for edge in result]
    return page


@server.tool(annotations=WRITE)
def cad_dimension_projection(job: str, dimensions: Annotated[list[Dimension], Field(min_length=1)]) -> dict:
    """在指定底图的可见边上建立可编辑 DXF 尺寸，回读测量值和句柄并输出 PDF、PNG、核查记录。"""
    path = projection_dir(job)
    return run_job(WORKSPACE, "dimensioned", {
        "base": str(path), "dimensions": [d.model_dump() for d in dimensions]
    }, LIBS)


@server.tool(annotations=WRITE)
def cad_render_sheet(source: str, paper_mm: Pair, scale: Annotated[float, Field(gt=0, allow_inf_nan=False)],
                     frame_mm: tuple[float, float, float, float], origin_model_mm: Pair = (0, 0)) -> dict:
    """固定比例渲染毫米 DXF。paper_mm 是宽、高，frame_mm 是纸面内框左、下、右、上边界。"""
    path = source_file(WORKSPACE, source, {".dxf"})
    return run_job(WORKSPACE, "render", {
        "source": str(path), "paper": paper_mm, "scale": scale, "frame": frame_mm, "origin": origin_model_mm
    }, LIBS)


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
