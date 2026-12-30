"""Small, read-only views of an automatic job. Do not infer coverage from a shared callout."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

FEATURE = re.compile(r"(?<![\w/])[a-z_]+/\d+(?![\w/])", re.ASCII)
PAGES = ("sheet", "supplement", "detail", "focus")
CHECKS = {
    "input": "先核实体、识别器及源文件",
    "layout": "核对漏排尺寸与图面",
    "section": "逐孔核对轴线、孔壁与剖切",
    "geometry": "核对真形、基准及落点",
    "design": "按设计依据确认规格或深度",
    "rounding": "核对原值与两位小数显示",
    "other": "逐条复核其余记录",
}


def category(message):
    if any(t in message for t in ("实体", "识别器", "未证实", "超时", "未通过核查", "体积积分")):
        return "input"
    if any(t in message for t in ("排布", "排版", "线交叉", "箭头遮挡", "轮廓穿入箭头")):
        return "layout"
    if "舍入" in message:
        return "rounding"
    if any(t in message for t in ("设计依据", "螺纹", "非平底孔", "总深")):
        return "design"
    if any(t in message for t in ("断面", "剖", "孔壁", "孔轴", "孔口")):
        return "section"
    if FEATURE.search(message) or "基准" in message:
        return "geometry"
    return "other"


def brief(result):
    """An index into the report, not a replacement for the underlying findings."""
    out = {
        key: result[key]
        for key in (
            "job",
            "source",
            "source_sha256",
            "conversion",
            "mode",
            "draft_state",
            "gap_count",
            "status",
            "manual_review_required",
            "warnings",
            "net_volume_mm3",
            "solid_count",
            "next_action",
            "dimension_count",
            "total_dimension_count",
            "sheet_count",
            "moved_to_focus",
            "derived_count",
            "unplaced_count",
            "section_count",
            "local_section_count",
            "sectioned_hole_count",
            "supplement_section_count",
            "supplement_dimension_count",
            "detail_section_count",
            "detail_dimension_count",
            "focus_dimension_count",
            "recovered_dimensions",
            "leader_crossing_count",
            "linear_crossing_count",
            "arrow_obstruction_count",
            "outline_obstruction_count",
            "dxf_dimension_clearance_check",
            "detail_unplaced_count",
        )
        if key in result
    }
    out["files"] = {
        name: path
        for name, path in result["files"].items()
        if name == "review.json" or (name.endswith((".pdf", ".dxf")) and name.split(".")[0] in PAGES)
    }
    missing = result["unsectioned_holes"]
    out["unsectioned_count"] = len(missing)
    if missing:
        out["first_unsectioned"] = missing[0]
    totals = Counter(map(category, result["coverage_gaps"]))
    out["checks"] = {k: {"count": totals[k], "action": text} for k, text in CHECKS.items() if totals[k]}
    return out


def verify_conversion(workspace, conversion, geometry_sha, *, pending=None):
    """Keep the original, conversion report and exact STEP used for projection together."""
    if not isinstance(conversion, dict) or conversion.get("step_sha256") != geometry_sha:
        raise ValueError("转换 STEP 与投影几何来源不符。")
    for key in ("source", "step", "report"):
        name = conversion.get(key)
        if not isinstance(name, str) or not name or ":" in name or name.startswith(("/", "\\")):
            raise ValueError("转换记录缺少文件路径。")
        path = workspace / name
        if pending is not None and key != "source":
            if path.parent != pending.parent / "conversion":
                raise ValueError("转换报告与暂存目录不一致。")
            path = pending / path.name
        if ".." in path.parts or not path.is_relative_to(workspace) or path.resolve() != path or not path.is_file():
            raise ValueError(f"原件或转换记录路径无效 {name}。")
        if key == "report":
            raw = path.read_bytes()
            digest = hashlib.sha256(raw)
        else:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256")
        if digest.hexdigest() != conversion.get(key + "_sha256"):
            raise ValueError(f"原件或转换文件已变更 {name}，请重新生成。")

    # The import report stores absolute paths. Permit moving the workspace as
    # a whole, but never follow those paths or accept a different relative file.
    record = json.loads(raw)
    try:
        root = Path(record["report"]).parents[len(Path(conversion["report"]).parts) - 1]
        stages = record["stages"]
        src = stages["source"]
        selected = record["selected_stage"]
        matches = (
            root.is_absolute()
            and all(Path(record[k]) == root / conversion[k] for k in ("source", "step", "report"))
            and Path(conversion["source"]).suffix.lower() == ".sldprt"
            and Path(conversion["step"]).suffix.lower() in (".step", ".stp")
            and all(record[k] is conversion[k] is True
                    for k in ("accepted", "review_required", "manual_review_required"))
            and record["status"] == conversion["status"] == "review_required"
            and isinstance(record["warnings"], list) and record["warnings"]
            and record["warnings"] == conversion["warnings"]
            and stages["geometry"]["accepted"] is True
            and all(stages[key]["ok"] is True and stages["geometry"][side]["valid"] is True
                    and stages[key]["sha256"] == stages["geometry"][side]["sha256"]
                    for key, side in (("native", "left"), ("independent", "right")))
            and src["accepted"] is True
            and src["sha256"] == record["source_sha256"] == conversion["source_sha256"]
            and src["configurations"] == conversion["configurations"]
            and isinstance(src["configurations"], list) and len(src["configurations"]) == 1
            and src["configurations"][0]["active"] is True
            and src["xt_length_unit"] == conversion["xt_length_unit"] == "m"
            and selected in ("native", "independent")
            and stages[selected]["sha256"] == record["step_sha256"] == geometry_sha
        )
    except (IndexError, KeyError, TypeError):
        matches = False
    if not matches:
        raise ValueError("转换报告与原件、配置或 STEP 记录不一致，需重新生成。")


def load_auto(workspace, job):
    """Only read direct children of this workspace and check v3 evidence before reuse."""
    if not isinstance(job, str) or not re.fullmatch(r"output[/\\]auto-[0-9a-f]{12}", job):
        raise ValueError("请使用自动任务返回的相对目录 output/auto-...。")
    workspace = workspace.resolve()
    path = (workspace / job).resolve()
    if path != workspace / job:
        raise ValueError("请提供本工程 cad_auto_three_view 返回的 job。")

    def artifact(name):
        p = path / name
        if p.resolve() != p or not p.is_file() or p.stat().st_size == 0:
            raise ValueError(f"任务文件缺失或路径无效 {name}。")
        return p

    result = json.loads(artifact("result.json").read_bytes())
    report_bytes = artifact("review.json").read_bytes()
    report = json.loads(report_bytes)
    if not (isinstance(result, dict) and isinstance(report, dict) and "files_sha256" in report):
        raise ValueError("任务记录格式无效。")
    manifest = report.get("files_sha256")
    required_keys = {
        "source_sha256",
        "coverage_gaps",
        "draft_state",
        "unsectioned_holes",
        "warnings",
        "dimension_count",
        "status",
        "manual_review_required",
        "gap_count",
        "source",
        "mode",
    }
    job_id = path.relative_to(workspace).as_posix()
    if (
        not isinstance(manifest, dict)
        or not required_keys <= result.keys()
        or result.get("job") != job_id
        or ("conversion" in result) != ("conversion" in report)
        or ("conversion" in report and "review_sha256" not in result)
        or report.get("status") != "review_required"
        or report.get("manual_review_required") is not True
        or not isinstance(report.get("coverage_gaps"), list)
        or report.get("gap_count") != len(report["coverage_gaps"])
        or any(
            report.get(k) != v for k, v in result.items() if k not in {"job", "files", "review_sha256"}
        )
        or result.get("files") != {f: f"{job_id}/{f}" for f in [*manifest, "result.json", "review.json"]}
        or (
            "review_sha256" in result
            and hashlib.sha256(report_bytes).hexdigest() != result["review_sha256"]
        )
    ):
        raise ValueError("审图报告与任务不一致，需重新生成。")
    required = {"geometry.json", "projection.dxf", "base.dxf", "sheet_data.json", "dimensions.json"}
    if not all(isinstance(report.get(k), dict) for k in ("engines", "features")):
        raise ValueError("自动任务缺少识别记录。")
    if "quiddity" in report["engines"]:
        required.add("quiddity.json")
    for page in PAGES:
        if page == "sheet" or report.get(page):
            required.update(f"{page}.{ext}" for ext in ("dxf", "png", "pdf"))
            if page != "sheet":
                required.add(f"{page}_dimensions.json")
    if not required <= manifest.keys():
        raise ValueError("自动任务文件清单不完整。")
    for name, expected in manifest.items():
        if not re.fullmatch(r"[a-z_0-9]+\.(json|dxf|pdf|png)", name):
            raise ValueError("任务清单包含无效的文件名。")
        with artifact(name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"任务文件已变更 {name}，需重新生成。")
    geometry = json.loads(artifact("geometry.json").read_bytes())
    if geometry.get("sha256") != report["source_sha256"]:
        raise ValueError("投影几何与源文件不一致。")
    if geometry.get("source_format") == "SLDPRT" and "conversion" not in report:
        raise ValueError("SLDPRT 任务缺少转换记录，需重新生成。")
    if "conversion" in report:
        conversion = report["conversion"]
        verify_conversion(workspace, conversion, report["source_sha256"])
        if (report["mode"] != "professional"
                or report["source"] != geometry.get("source")
                or report["source"] != Path(conversion["step"]).name
                or not all(w in report["warnings"] for w in conversion["warnings"])):
            raise ValueError("审图报告与转换来源不一致，需重新生成。")
    return path, report, result


def inspect_job(workspace, job, feature=None, offset=0, limit=10, check=None):
    if offset < 0 or not 1 <= limit <= 50 or (check is not None and check not in CHECKS):
        raise ValueError("offset 至少为 0，limit 为 1 至 50，check 须来自 checks。")
    path, report, result = load_auto(workspace, job)
    if not feature and not check:
        return {**brief(result), "features": report["features"]}
    out = {
        k: report[k]
        for k in ("source_sha256", "draft_state", "status", "manual_review_required", "warnings")
    }
    if "conversion" in report:
        out["conversion"] = report["conversion"]

    def page(rows):
        stop = offset + limit
        return {
            **out,
            "total": len(rows),
            "next_offset": stop if stop < len(rows) else None,
            "items": rows[offset:stop],
        }

    gaps = [(i, g) for i, g in enumerate(report["coverage_gaps"]) if not check or category(g) == check]
    if not feature or feature == "gaps":
        return page([{"index": i, "reason": g} for i, g in gaps])
    checks = {
        "crossings": "leader_crossings", "linear_crossings": "linear_crossings",
        "arrows": "arrow_obstructions", "outlines": "outline_obstructions",
    }
    if feature in checks:
        field = checks[feature]
        if check or field not in report:
            raise ValueError(f"请使用已执行对应净空检查的任务直接查询 {feature}。")
        return page(report[field])

    def read(name):
        data = json.loads((path / name).read_bytes())
        if data["source_sha256"] != report["source_sha256"]:
            raise ValueError(f"{name} 与源文件不一致。")
        return data

    index = defaultdict(dict)
    if "quiddity" in report["engines"] and report["engines"]["quiddity"]["ok"]:
        data = json.loads((path / "quiddity.json").read_bytes())["data"]
        if data["source_sha256"] != report["source_sha256"] or data["coordinate_space"] != "file":
            raise ValueError("特征与源文件不一致。")
        for row in data["records"]:
            key = row["id"]
            index[key]["recognition"] = row["evidence_status"]
            if key == feature:
                index[key]["recognizer_hints"] = row["parameters"]
    if report.get("gear"):
        index["spur_gears/0"]["geometry"] = report["gear"]
    dimensions = []
    for sheet in PAGES:
        if sheet != "sheet" and not report.get(sheet):
            continue
        info = report if sheet == "sheet" else report[sheet]
        data = read("dimensions.json" if sheet == "sheet" else f"{sheet}_dimensions.json")
        if (
            len(data["items"]) != info["dimension_count"]
            or [d["dimension_handle"] for d in data["items"]] != info["verified_handles"]
        ):
            raise ValueError("尺寸记录与审图报告不一致。")
        for item in data["items"]:
            dim = {
                "sheet": sheet,
                **{
                    k: item[k]
                    for k in (
                        "feature",
                        "view",
                        "dimension_handle",
                        "displayed",
                        "measured_mm",
                        "measured_deg",
                        "depth_mm",
                        "witness_id",
                        "points_verified",
                        "count",
                    )
                    if k in item
                },
            }
            sources = item.get("sources", [])
            group = item.get("circle_handles") or item.get("arc_handles")
            if group and len(group) == len(sources) and item["edge_a"] in group:
                dim.setdefault("witness_id", sources[group.index(item["edge_a"])])
            if feature in sources or feature == "dimensions":
                if item.get("circle_span"):
                    dim.update({k: item[k] for k in ("kind", "point_a", "point_b", "circle_span", "unsectioned")})
                dim["sources"] = sources
                dim["edges"] = [item[k] for k in ("edge_a", "edge_b") if k in item]
            dimensions.append(dim)
            for key in sources:
                index[key].setdefault("dimensions", []).append(dim)
        for row in data.get("derived", []):
            ref = row["reference"]
            for key in ref["sources"]:
                index[key].setdefault("derived", []).append(
                    {
                        "feature": ref["feature"],
                        "formula": row["formula"],
                        "depends": row["depends"],
                    }
                )
        for section in info["sections"] + info.get("local_sections", []):
            for proof in section.get("bores", []) + section.get("slots", []):
                key = proof.get("hole") or proof["slot"]
                record = {"sheet": sheet, "id": section["id"], "parent": section["parent"]}
                if key == feature:
                    record["proof"] = proof
                index[key].setdefault("sections", []).append(record)
    if feature == "dimensions":
        if check:
            raise ValueError("请用特征编号或特征族筛选待核项。")
        return page(dimensions)

    for key in report["unsectioned_holes"]:
        index[key]["unsectioned"] = True
    for i, gap in gaps:
        for key in dict.fromkeys(FEATURE.findall(gap)):
            index[key].setdefault("gap_indices", []).append(i)
            if key == feature:
                index[key].setdefault("reasons", []).append(gap)
    rows = [
        {"id": key, **row}
        for key, row in index.items()
        if (feature == key or feature == key.partition("/")[0]) and (not check or "gap_indices" in row)
    ]
    if not rows and not check:
        raise ValueError("本任务未找到该特征，请按 features 的族名或完整编号查询。")
    return page(rows)
