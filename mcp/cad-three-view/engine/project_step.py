"""Write a 1:1 first-angle projection base and its OCCT geometry evidence."""
import argparse
import hashlib
import json
import math
import multiprocessing
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import ezdxf
from ezdxf import bbox
from hlr_curves import collect, join_visible, shapes
from OCP.BRep import BRep_Tool
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.collections import Sequence_TCollection_AsciiString
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer


def unit(vector):
    length = math.hypot(*vector)
    if not math.isfinite(length) or length < 1e-12:
        raise ValueError("方向向量必须为有限的非零向量。")
    return tuple(v / length for v in vector)


def cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])


def view_directions(front_normal, screen_right):
    front, right = unit(front_normal), unit(screen_right)
    if abs(sum(a*b for a, b in zip(front, right, strict=True))) > 1e-8:
        raise ValueError("主视方向与图面向右方向必须垂直。")
    up = unit(cross(front, right))
    return {"front": (front, right), "top": (up, right), "left": (tuple(-a for a in right), front)}


def supplementary_geometry(shape):
    """Count topology outside faces and solids without flattening the STEP assembly."""
    def count(kind, avoid):
        explorer = TopExp_Explorer(shape, kind, avoid)
        n = 0
        while explorer.More():
            n += 1
            explorer.Next()
        return n

    faces = count(TopAbs_FACE, TopAbs_SOLID)
    edges = count(TopAbs_EDGE, TopAbs_FACE)
    points = count(TopAbs_VERTEX, TopAbs_EDGE)
    if faces or edges or points:
        return {"extra_faces": faces, "independent_edges": edges, "isolated_vertices": points,
                "solid_only": not faces}


def supplementary_warning(data):
    counts = f"STEP 含独立边 {data['independent_edges']} 条、孤立点 {data['isolated_vertices']} 个"
    if data["solid_only"]:
        return counts + "，投影与测量仅使用唯一实体，请复核附加点线的设计意图。"
    return counts + f"、实体外附面 {data['extra_faces']} 个，保留原几何，请复核附面的用途与外形尺寸。"


def read_step(source):
    reader = STEPControl_Reader()
    if reader.ReadFile(str(source)) != IFSelect_RetDone:
        raise ValueError("几何内核未能打开 STEP。")
    lengths = Sequence_TCollection_AsciiString()
    reader.FileUnits(lengths, Sequence_TCollection_AsciiString(), Sequence_TCollection_AsciiString())
    units = [lengths.Value(i).ToCString() for i in range(1, lengths.Length() + 1)]
    if not units:
        raise ValueError("模型未返回长度单位，请先核对源文件。")
    reader.SetSystemLengthUnit(1.0)  # OCCT target length unit in millimetres.
    roots = reader.NbRootsForTransfer()
    if roots < 1 or not math.isclose(reader.SystemLengthUnit(), 1.0) or reader.TransferRoots() != roots:
        raise ValueError("STEP 根节点或单位转换未全部完成。")
    shape = reader.OneShape()
    if shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError("源文件未返回有效形体。")
    solids = shapes(shape, TopAbs_SOLID)
    if not solids:
        raise ValueError("源文件未返回实体。")
    volumes = []
    for body in solids:
        shells = shapes(body, TopAbs_SHELL)
        if not shells or not all(BRep_Tool.IsClosed_s(shell) for shell in shells):
            raise ValueError("实体包含开放壳体，体积需要另行核查。")
        props = GProp_GProps()
        estimate = BRepGProp.VolumeProperties_s(body, props, 1e-10, True, False)
        volume = props.Mass()
        if not math.isfinite(volume) or volume <= 0:
            raise ValueError("实体体积无效，请复核实体朝向。")
        volumes.append({"volume_mm3": volume, "estimated_relative_integration_error": estimate})
    if len(solids) == 1 and shape.ShapeType() != TopAbs_SOLID:
        extra = supplementary_geometry(shape)
        if extra:
            volumes[0]["supplementary_geometry"] = extra
            if extra["solid_only"]:
                # Use the located subshape, never rebuild or reindex Quiddity's faces.
                shape = solids[0]
    return shape, units, volumes


def projected_curves(shape, normal, right):
    hlr = HLRBRep_Algo()
    hlr.Add(shape, 0)
    axes = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*normal), gp_Dir(*right))
    hlr.Projector(HLRAlgo_Projector(axes))
    hlr.Update()
    hlr.Hide()
    edges = HLRBRep_HLRToShape(hlr)
    return {
        "hidden": collect([edges.HCompound(), edges.OutLineHCompound()]),
        "visible": join_visible(collect([edges.VCompound(), edges.OutLineVCompound()])),
    }


def project_file_view(source, source_sha, direction):
    # Reread the original STEP in an isolated OCCT process. Transferring a
    # serialised intermediate shape can perturb the HLR coordinates.
    if digest(source) != source_sha:
        raise ValueError("投影期间源文件发生变化。")
    shape, _, _ = read_step(source)
    return projected_curves(shape, *direction)


def project_views(source, source_sha, shape, directions, probed, workers):
    pending = [d for d in directions.values() if d not in probed]
    if workers and len(pending) > 1:
        try:
            with ProcessPoolExecutor(
                max_workers=min(workers, len(pending) - 1), mp_context=multiprocessing.get_context("spawn")
            ) as pool:
                jobs = {d: pool.submit(project_file_view, source, source_sha, d) for d in pending[1:]}
                probed[pending[0]] = projected_curves(shape, *pending[0])
                for d, job in jobs.items():
                    probed[d] = job.result()
        except (BrokenProcessPool, OSError):
            # A restricted host may not support worker processes. Keep exact
            # projection for every missing view, with the same geometry checks.
            pass
    for d in pending:
        if d not in probed:
            probed[d] = projected_curves(shape, *d)
    if digest(source) != source_sha:
        raise ValueError("投影期间源文件发生变化。")
    return probed


def draw_curve(layout, curve, layer):
    attributes = {"layer": layer}
    kind = curve["type"]
    if kind == "line":
        return layout.add_line(*curve["points"], dxfattribs=attributes)
    if kind == "circle":
        return layout.add_circle(curve["center"], curve["radius"], dxfattribs=attributes)
    if kind == "arc":
        return layout.add_arc(curve["center"], curve["radius"], curve["start_angle"],
                              curve["end_angle"], dxfattribs=attributes)
    if kind == "polyline":
        return layout.add_lwpolyline(curve["points"], dxfattribs=attributes)
    raise ValueError(f"未知曲线类型 {kind}")


def digest(source):
    with source.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def projection_workers(faces, raw_threads):
    # A few unsimplified helical faces can dominate exact HLR even on small parts.
    # Otherwise, reuse the loaded shape on Windows up to the largest measured fixture.
    parallel = faces >= 80 and (os.name != "nt" or faces > 664 or raw_threads)
    return min(2, (os.cpu_count() or 1) - 1) if parallel else 0


def project(source, destination, directions, *, loaded=None, probed=None, raw_threads=False):
    source_sha = digest(source)
    shape, source_units, volumes = loaded if loaded is not None else read_step(source)
    doc = ezdxf.new("R2018")
    doc.units = 4
    doc.header["$MEASUREMENT"] = 1
    doc.linetypes.new("GBT_HIDDEN", dxfattribs={"pattern": [3.0, 2.0, -1.0]})
    doc.layers.new("HIDDEN", dxfattribs={"linetype": "GBT_HIDDEN", "lineweight": 25})
    doc.layers.new("OUTLINE", dxfattribs={"lineweight": 50})
    views, groups, bounds = {}, {}, {}
    workers = projection_workers(len(shapes(shape, TopAbs_FACE)), raw_threads)
    projections = project_views(source, source_sha, shape, directions, probed or {}, workers)
    for name, (normal, right) in directions.items():
        curves = projections[normal, right]
        groups[name] = []
        for visibility, layer in (("hidden", "HIDDEN"), ("visible", "OUTLINE")):
            for curve in curves[visibility]:
                entity = draw_curve(doc.modelspace(), curve, layer)
                curve["dxf_handle"] = entity.dxf.handle
                groups[name].append(entity)
        if not curves["visible"]:
            raise ValueError(f"{name} 未取得可见轮廓。")
        bounds[name] = bbox.extents(groups[name])
        views[name] = {"normal_toward_viewer": normal, "screen_right": right,
                       "screen_up": cross(normal, right), **curves}

    gap = max(10.0, 0.2 * max(max(b.size.x, b.size.y) for b in bounds.values()))
    front, top, left = (bounds[name] for name in ("front", "top", "left"))
    offsets = {"front": (0.0, 0.0),
               "top": (0.0, min(front.extmin.y, left.extmin.y) - top.extmax.y - gap),
               "left": (max(front.extmax.x, top.extmax.x) - left.extmin.x + gap, 0.0)}
    for name, (dx, dy) in offsets.items():
        views[name]["dxf_offset_mm"] = [dx, dy]
        for entity in groups[name]:
            entity.translate(dx, dy, 0)
    warnings = ["投影底图需补标零件尺寸、完成图纸排版并复核。DXF 与源 STEP 的动态关联未验证。"]
    if len(volumes) > 1:
        warnings.append("多实体分别列出体积；实体重叠与装配净体积需单独核查。")
    if extra := volumes[0].get("supplementary_geometry"):
        warnings.append(supplementary_warning(extra))
    evidence = {"source": source.name, "sha256": source_sha, "source_length_units": source_units,
                "model_units": "mm", "solid_count": len(volumes), "bodies": volumes,
                "net_volume_mm3": volumes[0]["volume_mm3"] if len(volumes) == 1 else None,
                "curve_sampling_target_mm": 0.0015, "first_angle": True, "views": views,
                "status": "review_required", "manual_review_required": True, "warnings": warnings}
    if digest(source) != source_sha:
        raise ValueError("输入文件在读取期间发生变化，请重新运行。")
    dxf_path = destination / "projection.dxf"
    doc.saveas(dxf_path)
    reopened = ezdxf.readfile(dxf_path)
    expected = {e.dxf.handle for items in groups.values() for e in items}
    if reopened.units != 4 or {e.dxf.handle for e in reopened.modelspace()} != expected:
        raise ValueError("DXF 回读单位或投影实体记录与写入结果不一致。")
    with (destination / "geometry.json").open("w", encoding="utf-8") as stream:
        json.dump(evidence, stream, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description="从 STEP 提取第一角三视图轮廓和几何记录")
    parser.add_argument("step", type=Path)
    parser.add_argument("output_directory", type=Path, help="新的输出目录")
    parser.add_argument("--front", nargs=3, type=float, default=(0, -1, 0),
                        metavar=("X", "Y", "Z"), help="从模型指向主视观察者的方向")
    parser.add_argument("--right", nargs=3, type=float, default=(1, 0, 0),
                        metavar=("X", "Y", "Z"), help="主视图面向右的方向")
    args = parser.parse_args()
    source, target = args.step.resolve(), args.output_directory.resolve()
    if not source.is_file() or source.suffix.lower() not in {".step", ".stp"}:
        parser.error("请输入存在的 STEP/STP 文件。")
    if target.exists():
        parser.error("输出目录已存在，请选用新的目录。")
    directions = view_directions(args.front, args.right)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        result = Path(temp) / "result"
        result.mkdir()
        project(source, result, directions)
        result.rename(target)
    print(target)


if __name__ == "__main__":
    main()
