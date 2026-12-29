#!/usr/bin/env python3
"""Token-efficient 3-tier drawing & image reader (Vector -> Local RapidOCR -> Targeted Crops).

Designed for mechanical engineering drawings (PDF/DXF/PNG/JPG) and general images.
Minimizes LLM vision token usage while improving numeric and geometric accuracy:
  Tier 1: Exact vector text extraction (PDF via PyMuPDF, DXF via ezdxf) - 0 vision tokens.
  Tier 2: Offline CPU RapidOCR (ONNX) with tiled fallback for high-res sheets - 0 LLM tokens.
  Tier 3: Compact overview image + clustered high-res crops for low-confidence/title-block zones.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image

PT_PER_MM = 72.0 / 25.4
DIM_RE = re.compile(
    r"(?:(?:[ØΦφRrCcMmSs]|SØ|SR)\s*\d+(?:\.\d+)?|\d+(?:\.\d+)?\s*(?:mm|°|deg|×\s*\d|x\s*\d)|±\s*[0-9O]\.?\d*|^\s*[\(\+\-]?\d+(?:\.\d+)?[\)]?\s*$)"
)
PHI_SUSPECT_RE = re.compile(r"(?:^|\s)(?:0[1-9]\d*(?:\.\d+)?|[OQo][1-9]\d*(?:\.\d+)?)(?:\s|$)")
LETTER_ZERO_RE = re.compile(r"(?:[CcRrMm±\+\-][Oo]\.\d+)")
SYMBOL_SUSPECT_RE = re.compile(r"[?□|]|^[0OoIl1]$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_ezdxf():
    import ezdxf
    return ezdxf


_OCR_ENGINE = None


def get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def classify_zone(bbox_norm: list[float]) -> str:
    x0, y0, x1, y1 = bbox_norm
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if cx >= 0.52 and cy >= 0.78:
        return "title_block"
    if cx < 0.52 and cy >= 0.80:
        return "notes"
    return "drawing_body"


def grid_tag(bbox_norm: list[float]) -> str:
    cx = (bbox_norm[0] + bbox_norm[2]) / 2.0
    cy = (bbox_norm[1] + bbox_norm[3]) / 2.0
    col = "L" if cx < 0.333 else ("C" if cx < 0.667 else "R")
    row = "T" if cy < 0.333 else ("M" if cy < 0.667 else "B")
    return f"{row}{col}"


def item_flags(text: str, conf: float, source: str) -> list[str]:
    flags = []
    if source == "ocr" and conf < 0.88:
        flags.append("low_conf")
    if DIM_RE.search(text):
        flags.append("dim_candidate")
    if source == "ocr" and PHI_SUSPECT_RE.search(text):
        flags.append("phi_suspect")
    if LETTER_ZERO_RE.search(text):
        flags.append("O_vs_0_check")
    if SYMBOL_SUSPECT_RE.search(text):
        flags.append("symbol_check")
    return flags


def extract_pdf_vector_text(page: fitz.Page) -> list[dict[str, Any]]:
    w, h = float(page.rect.width), float(page.rect.height)
    if w <= 0 or h <= 0:
        return []
    raw = page.get_text("dict")
    items = []
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            d = line.get("dir", (1.0, 0.0))
            angle_deg = round(math.degrees(math.atan2(-d[1], d[0])) % 360.0, 1)
            spans = line.get("spans", [])
            line_text = "".join(s.get("text", "") for s in spans).strip()
            if not line_text:
                continue
            bx0, by0, bx1, by1 = line["bbox"]
            bbox_norm = [
                round(max(0.0, bx0 / w), 5),
                round(max(0.0, by0 / h), 5),
                round(min(1.0, bx1 / w), 5),
                round(min(1.0, by1 / h), 5),
            ]
            font_sz = round(max((float(s.get("size", 0)) for s in spans), default=0.0), 2)
            items.append(
                {
                    "text": line_text,
                    "conf": 1.0,
                    "source": "vector",
                    "bbox_norm": bbox_norm,
                    "angle_deg": angle_deg,
                    "font_pt": font_sz,
                    "zone": classify_zone(bbox_norm),
                    "grid": grid_tag(bbox_norm),
                    "flags": item_flags(line_text, 1.0, "vector"),
                }
            )
    return items


def render_pdf_page_rgb(page: fitz.Page, dpi: int = 220, max_side: int = 4200) -> tuple[np.ndarray, int]:
    w_in = page.rect.width / 72.0
    h_in = page.rect.height / 72.0
    eff_dpi = float(dpi)
    if max(w_in, h_in) * eff_dpi > max_side:
        eff_dpi = max_side / max(w_in, h_in)
    eff_dpi_int = max(72, int(round(eff_dpi)))
    pix = page.get_pixmap(dpi=eff_dpi_int, alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 4:
        arr = arr[:, :, :3]
    return arr.copy(), eff_dpi_int


def load_image_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.array(im.convert("RGB"))


def _overlap_metrics(a: list[float], b: list[float]) -> tuple[float, float]:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    if inter <= 0:
        return 0.0, 0.0
    aa = max(1e-9, (a[2] - a[0]) * (a[3] - a[1]))
    ba = max(1e-9, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / (aa + ba - inter), inter / min(aa, ba)


def _dedupe_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Prefer vector > longer text (avoid tile-truncated fragments) > higher confidence
    ordered = sorted(
        items,
        key=lambda x: (1 if x["source"] == "vector" else 0, len(x["text"].replace(" ", "")), x["conf"]),
        reverse=True,
    )
    kept: list[dict[str, Any]] = []
    for cand in ordered:
        c_norm = cand["text"].replace(" ", "")
        dup = False
        for k in kept:
            k_norm = k["text"].replace(" ", "")
            ov, ios = _overlap_metrics(cand["bbox_norm"], k["bbox_norm"])
            if ov > 0.45:
                dup = True
                break
            if ov > 0.15 and c_norm == k_norm:
                dup = True
                break
            # Drop tile-edge truncated fragments contained inside a longer kept detection
            if ios > 0.72 and c_norm and (c_norm in k_norm):
                dup = True
                break
        if not dup:
            kept.append(cand)
    kept.sort(key=lambda x: (round(x["bbox_norm"][1], 2), x["bbox_norm"][0]))
    return kept


def run_rapidocr_on_rgb(img_rgb: np.ndarray, tiled: bool = False) -> list[dict[str, Any]]:
    ocr = get_ocr_engine()
    h, w = img_rgb.shape[:2]

    def _run_patch(patch_rgb: np.ndarray, ox: int, oy: int) -> list[dict[str, Any]]:
        res, _ = ocr(cv2.cvtColor(patch_rgb, cv2.COLOR_RGB2BGR))
        out = []
        if not res:
            return out
        for box, txt, score in res:
            txt_clean = str(txt).strip()
            if not txt_clean:
                continue
            xs = [float(pt[0]) + ox for pt in box]
            ys = [float(pt[1]) + oy for pt in box]
            bbox_norm = [
                round(max(0.0, min(xs) / w), 5),
                round(max(0.0, min(ys) / h), 5),
                round(min(1.0, max(xs) / w), 5),
                round(min(1.0, max(ys) / h), 5),
            ]
            # Estimate box orientation from top edge vector
            dx = float(box[1][0] - box[0][0])
            dy = float(box[1][1] - box[0][1])
            angle_deg = round(math.degrees(math.atan2(-dy, dx)) % 360.0, 1)
            conf = round(float(score), 4)
            out.append(
                {
                    "text": txt_clean,
                    "conf": conf,
                    "source": "ocr",
                    "bbox_norm": bbox_norm,
                    "angle_deg": angle_deg,
                    "zone": classify_zone(bbox_norm),
                    "grid": grid_tag(bbox_norm),
                    "flags": item_flags(txt_clean, conf, "ocr"),
                }
            )
        return out

    items = _run_patch(img_rgb, 0, 0)
    if tiled and max(w, h) >= 1600:
        # 2x2 overlapping tiles (12% overlap) to catch tiny decimals & tolerances
        ov_x = int(w * 0.06)
        ov_y = int(h * 0.06)
        mx, my = w // 2, h // 2
        tiles = [
            (0, 0, min(w, mx + ov_x), min(h, my + ov_y)),
            (max(0, mx - ov_x), 0, w, min(h, my + ov_y)),
            (0, max(0, my - ov_y), min(w, mx + ov_x), h),
            (max(0, mx - ov_x), max(0, my - ov_y), w, h),
        ]
        for x0, y0, x1, y1 in tiles:
            items.extend(_run_patch(img_rgb[y0:y1, x0:x1], x0, y0))
    return _dedupe_items(items)


def cluster_boxes(boxes: list[list[float]], pad: float = 0.045, max_clusters: int = 4) -> list[list[float]]:
    if not boxes:
        return []
    expanded = [[max(0.0, b[0] - pad), max(0.0, b[1] - pad), min(1.0, b[2] + pad), min(1.0, b[3] + pad)] for b in boxes]
    clusters: list[tuple[list[float], int]] = []
    for box in expanded:
        merged = False
        for i, (cb, cnt) in enumerate(clusters):
            if not (box[2] < cb[0] or box[0] > cb[2] or box[3] < cb[1] or box[1] > cb[3]):
                clusters[i] = ([min(cb[0], box[0]), min(cb[1], box[1]), max(cb[2], box[2]), max(cb[3], box[3])], cnt + 1)
                merged = True
                break
        if not merged:
            clusters.append((box, 1))
    # Second merge pass
    changed = True
    while changed:
        changed = False
        out: list[tuple[list[float], int]] = []
        for box, cnt in clusters:
            merged = False
            for i, (cb, ccnt) in enumerate(out):
                if not (box[2] < cb[0] or box[0] > cb[2] or box[3] < cb[1] or box[1] > cb[3]):
                    out[i] = (
                        [min(cb[0], box[0]), min(cb[1], box[1]), max(cb[2], box[2]), max(cb[3], box[3])],
                        ccnt + cnt,
                    )
                    merged = True
                    changed = True
                    break
            if not merged:
                out.append((box, cnt))
        clusters = out
    clusters.sort(key=lambda x: x[1], reverse=True)
    return [c[0] for c in clusters[:max_clusters]]


def save_overview(img_rgb: np.ndarray, dest: Path, max_width: int = 1400) -> dict[str, Any]:
    h, w = img_rgb.shape[:2]
    im = Image.fromarray(img_rgb)
    if w > max_width:
        nh = max(1, int(round(h * (max_width / w))))
        im = im.resize((max_width, nh), Image.Resampling.LANCZOS)
    im.save(dest, format="JPEG", quality=85, optimize=True)
    return {"path": str(dest), "width_px": im.width, "height_px": im.height, "bytes": dest.stat().st_size}


def save_crop(img_rgb: np.ndarray, box_norm: list[float], dest: Path, max_side: int = 1200) -> dict[str, Any]:
    h, w = img_rgb.shape[:2]
    x0 = max(0, int(math.floor(box_norm[0] * w)))
    y0 = max(0, int(math.floor(box_norm[1] * h)))
    x1 = min(w, int(math.ceil(box_norm[2] * w)))
    y1 = min(h, int(math.ceil(box_norm[3] * h)))
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return {}
    im = Image.fromarray(img_rgb[y0:y1, x0:x1])
    if max(im.width, im.height) > max_side:
        scale = max_side / max(im.width, im.height)
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.Resampling.LANCZOS)
    im.save(dest, format="PNG", optimize=True)
    return {
        "path": str(dest),
        "bbox_norm": [round(v, 4) for v in box_norm],
        "width_px": im.width,
        "height_px": im.height,
        "bytes": dest.stat().st_size,
    }


def analyze_dxf(path: Path, out_dir: Path) -> dict[str, Any]:
    ezdxf = ensure_ezdxf()
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    items = []
    idx = 1
    for dim in msp.query("DIMENSION"):
        val = float(dim.get_measurement())
        shown = []
        if dim.dxf.geometry in doc.blocks:
            shown = [t.plain_text().strip() for t in doc.blocks[dim.dxf.geometry].query("MTEXT TEXT") if t.plain_text().strip()]
        items.append(
            {
                "id": f"D{idx:03d}",
                "source": "dxf_dimension",
                "handle": dim.dxf.handle,
                "layer": dim.dxf.layer,
                "measurement": round(val, 6),
                "display": shown,
                "override_text": dim.dxf.get("text", ""),
            }
        )
        idx += 1
    texts = []
    for i, e in enumerate(msp.query("TEXT MTEXT"), 1):
        t = e.plain_text().strip()
        if not t:
            continue
        pos = e.dxf.insert if e.dxf.hasattr("insert") else (0.0, 0.0, 0.0)
        texts.append(
            {
                "id": f"T{i:03d}",
                "source": "dxf_text",
                "handle": e.dxf.handle,
                "layer": e.dxf.layer,
                "text": t,
                "pos_mm": [round(float(pos[0]), 3), round(float(pos[1]), 3)],
            }
        )
    result = {
        "input": str(path),
        "sha256": sha256_file(path),
        "kind": "dxf",
        "units_code": int(doc.units),
        "dimension_count": len(items),
        "text_count": len(texts),
        "dimensions": items,
        "texts": texts,
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        f"FILE: {path.name} (DXF, units_code={doc.units}, sha256={result['sha256'][:12]})",
        f"DIMENSIONS ({len(items)}):",
    ]
    for d in items:
        lines.append(f"  {d['id']} [{d['layer']}] meas={d['measurement']:.4f} display={d['display']}")
    lines.append(f"TEXTS ({len(texts)}):")
    for t in texts[:80]:
        lines.append(f"  {t['id']} [{t['layer']}] ({t['pos_mm'][0]},{t['pos_mm'][1]}): {t['text']}")
    (out_dir / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def analyze_visual(
    path: Path,
    out_dir: Path,
    page_spec: str = "1",
    mode: str = "auto",
    dpi: int = 220,
    tiled: bool = True,
    max_crops: int = 3,
    is_drawing: bool = True,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    ext = path.suffix.lower()
    crops_dir = out_dir / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)
    digest = sha256_file(path)

    pages_data = []
    if ext == ".pdf":
        with fitz.open(path) as doc:
            total_pages = len(doc)
            if page_spec.lower() == "all":
                page_indices = list(range(total_pages))
            else:
                page_indices = [int(p.strip()) - 1 for p in page_spec.split(",") if p.strip()]
            for pi in page_indices:
                if pi < 0 or pi >= total_pages:
                    raise ValueError(f"Page {pi + 1} out of range (1..{total_pages})")
                page = doc[pi]
                w_mm = round(page.rect.width / PT_PER_MM, 2)
                h_mm = round(page.rect.height / PT_PER_MM, 2)
                vec_items = extract_pdf_vector_text(page) if mode in ("auto", "vector", "hybrid") else []
                body_vec = [x for x in vec_items if x["zone"] == "drawing_body"]

                need_ocr = False
                if mode in ("ocr", "hybrid"):
                    need_ocr = True
                elif mode == "auto":
                    # Auto-trigger OCR if PDF is scanned OR CAD SHX strokes left drawing body nearly empty
                    if len(vec_items) < 6 or (is_drawing and len(body_vec) < 4):
                        need_ocr = True

                img_rgb, eff_dpi = render_pdf_page_rgb(page, dpi=dpi)
                ocr_items = run_rapidocr_on_rgb(img_rgb, tiled=tiled) if need_ocr else []
                merged = _dedupe_items(vec_items + ocr_items)
                for idx, it in enumerate(merged, 1):
                    it["id"] = f"P{pi + 1}_{idx:03d}"

                tag = f"p{pi + 1}"
                overview = save_overview(img_rgb, out_dir / f"overview_{tag}.jpg")
                crop_list = []
                if is_drawing:
                    tb_crop = save_crop(img_rgb, [0.50, 0.74, 1.0, 1.0], crops_dir / f"{tag}_title_block.png")
                    if tb_crop:
                        tb_crop["role"] = "title_block"
                        crop_list.append(tb_crop)

                review_flags = {"low_conf", "symbol_check", "phi_suspect", "O_vs_0_check"}
                low_boxes = [x["bbox_norm"] for x in merged if review_flags.intersection(x["flags"])]
                for ci, cb in enumerate(cluster_boxes(low_boxes, pad=0.05, max_clusters=max_crops), 1):
                    cmeta = save_crop(img_rgb, cb, crops_dir / f"{tag}_review_{ci:02d}.png")
                    if cmeta:
                        cmeta["role"] = "suspect_or_low_conf"
                        crop_list.append(cmeta)

                strategy = "hybrid" if (vec_items and ocr_items) else ("vector" if vec_items else "ocr")
                pages_data.append(
                    {
                        "page": pi + 1,
                        "total_pages": total_pages,
                        "paper_mm": [w_mm, h_mm],
                        "render_dpi": round(eff_dpi, 1),
                        "image_px": [int(img_rgb.shape[1]), int(img_rgb.shape[0])],
                        "strategy_used": strategy,
                        "vector_count": len(vec_items),
                        "ocr_count": len(ocr_items),
                        "merged_count": len(merged),
                        "overview": overview,
                        "crops": crop_list,
                        "items": merged,
                    }
                )
    else:
        img_rgb = load_image_rgb(path)
        ocr_items = run_rapidocr_on_rgb(img_rgb, tiled=tiled)
        for idx, it in enumerate(ocr_items, 1):
            it["id"] = f"T{idx:03d}"
        overview = save_overview(img_rgb, out_dir / "overview.jpg")
        crop_list = []
        if is_drawing and img_rgb.shape[1] >= 1200:
            tb_crop = save_crop(img_rgb, [0.50, 0.74, 1.0, 1.0], crops_dir / "title_block.png")
            if tb_crop:
                tb_crop["role"] = "title_block"
                crop_list.append(tb_crop)
        review_flags = {"low_conf", "symbol_check", "phi_suspect", "O_vs_0_check"}
        low_boxes = [x["bbox_norm"] for x in ocr_items if review_flags.intersection(x["flags"])]
        for ci, cb in enumerate(cluster_boxes(low_boxes, pad=0.05, max_clusters=max_crops), 1):
            cmeta = save_crop(img_rgb, cb, crops_dir / f"review_{ci:02d}.png")
            if cmeta:
                cmeta["role"] = "suspect_or_low_conf"
                crop_list.append(cmeta)
        pages_data.append(
            {
                "page": 1,
                "total_pages": 1,
                "image_px": [int(img_rgb.shape[1]), int(img_rgb.shape[0])],
                "strategy_used": "ocr",
                "vector_count": 0,
                "ocr_count": len(ocr_items),
                "merged_count": len(ocr_items),
                "overview": overview,
                "crops": crop_list,
                "items": ocr_items,
            }
        )

    elapsed = round(time.perf_counter() - t0, 2)
    result = {
        "input": str(path),
        "sha256": digest,
        "kind": "pdf" if ext == ".pdf" else "image",
        "elapsed_sec": elapsed,
        "pages": pages_data,
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build ultra-compact summary.txt to minimize LLM input tokens
    summary_lines = [
        f"FILE: {path.name} | sha256={digest[:12]} | elapsed={elapsed}s | pages={len(pages_data)}",
    ]
    for pg in pages_data:
        dim_info = f"paper={pg['paper_mm'][0]}x{pg['paper_mm'][1]}mm " if "paper_mm" in pg else ""
        summary_lines.append(
            f"\n=== PAGE {pg['page']}/{pg['total_pages']} ({dim_info}px={pg['image_px'][0]}x{pg['image_px'][1]} "
            f"strategy={pg['strategy_used']} vec={pg['vector_count']} ocr={pg['ocr_count']} merged={pg['merged_count']}) ==="
        )
        summary_lines.append(f"OVERVIEW: {pg['overview']['path']} ({pg['overview']['width_px']}x{pg['overview']['height_px']}, {pg['overview']['bytes']//1024}KB)")
        if pg["crops"]:
            summary_lines.append("CROPS (open only what needs visual verification):")
            for c in pg["crops"]:
                summary_lines.append(f"  - [{c['role']}] {c['path']} box={c['bbox_norm']} ({c['bytes']//1024}KB)")

        for zone_key, title in [("title_block", "TITLE_BLOCK"), ("notes", "NOTES"), ("drawing_body", "DRAWING_BODY")]:
            zitems = [x for x in pg["items"] if x["zone"] == zone_key]
            if not zitems:
                continue
            summary_lines.append(f"\n[{title}] ({len(zitems)} items):")
            for it in zitems:
                c = it["bbox_norm"]
                cx, cy = (c[0] + c[2]) / 2.0, (c[1] + c[3]) / 2.0
                fl = f" !{','.join(it['flags'])}" if it["flags"] else ""
                conf_s = "" if it["source"] == "vector" else f" c={it['conf']:.2f}"
                ang_s = f" a={it['angle_deg']:.0f}" if abs(it["angle_deg"]) > 5 and abs(it["angle_deg"] - 360) > 5 else ""
                summary_lines.append(f"  {it['id']} [{it['grid']} {cx:.2f},{cy:.2f}]{conf_s}{ang_s}: {it['text']}{fl}")

    (out_dir / "summary.txt").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    return result


def do_crop(path: Path, box: list[float], out_png: Path, page_num: int = 1, dpi: int = 320) -> dict[str, Any]:
    ext = path.suffix.lower()
    if ext == ".pdf":
        with fitz.open(path) as doc:
            page = doc[page_num - 1]
            # Clip directly in PDF vector space for razor-sharp text at 320 DPI!
            w, h = page.rect.width, page.rect.height
            clip = fitz.Rect(box[0] * w, box[1] * h, box[2] * w, box[3] * h)
            pix = page.get_pixmap(dpi=dpi, clip=clip, alpha=False)
            out_png.parent.mkdir(parents=True, exist_ok=True)
            pix.save(out_png)
            return {"path": str(out_png), "bbox_norm": box, "width_px": pix.width, "height_px": pix.height, "dpi": dpi}
    img_rgb = load_image_rgb(path)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    return save_crop(img_rgb, box, out_png, max_side=1800)


def main():
    parser = argparse.ArgumentParser(description="3-tier token-efficient drawing/image reader (Vector + RapidOCR + Crops)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="Analyze PDF, DXF, or image into compact summary + JSON + overview + targeted crops")
    pa.add_argument("input", type=Path, help="Input PDF, DXF, or raster image")
    pa.add_argument("--out", type=Path, required=True, help="Output cache directory")
    pa.add_argument("--page", default="1", help="PDF page number(s), e.g. '1', '1,2', or 'all'")
    pa.add_argument("--mode", choices=["auto", "vector", "ocr", "hybrid"], default="auto")
    pa.add_argument("--dpi", type=int, default=220, help="PDF render DPI for OCR/crops")
    pa.add_argument("--no-tiled", action="store_true", help="Disable 2x2 tiled OCR pass")
    pa.add_argument("--max-crops", type=int, default=3, help="Max low-confidence review crops per page")
    pa.add_argument("--general-image", action="store_true", help="Treat as general image (skip engineering title-block crop)")

    pc = sub.add_parser("crop", help="Extract one surgical high-res PNG crop by normalized bbox [x0 y0 x1 y1]")
    pc.add_argument("input", type=Path)
    pc.add_argument("--box", nargs=4, type=float, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    pc.add_argument("--out", type=Path, required=True)
    pc.add_argument("--page", type=int, default=1)
    pc.add_argument("--dpi", type=int, default=320)

    args = parser.parse_args()
    src = args.input.resolve()
    if not src.is_file():
        parser.error(f"Input file not found: {src}")

    if args.cmd == "analyze":
        args.out.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() == ".dxf":
            res = analyze_dxf(src, args.out)
            print(json.dumps({"status": "ok", "summary": str(args.out / "summary.txt"), "dimensions": res["dimension_count"], "texts": res["text_count"]}, ensure_ascii=False))
        else:
            res = analyze_visual(
                src,
                args.out,
                page_spec=args.page,
                mode=args.mode,
                dpi=args.dpi,
                tiled=not args.no_tiled,
                max_crops=args.max_crops,
                is_drawing=not args.general_image,
            )
            pg0 = res["pages"][0]
            print(
                json.dumps(
                    {
                        "status": "ok",
                        "elapsed_sec": res["elapsed_sec"],
                        "summary": str(args.out / "summary.txt"),
                        "result_json": str(args.out / "result.json"),
                        "page1_strategy": pg0["strategy_used"],
                        "page1_items": pg0["merged_count"],
                        "page1_crops": len(pg0["crops"]),
                    },
                    ensure_ascii=False,
                )
            )
    elif args.cmd == "crop":
        info = do_crop(src, args.box, args.out, page_num=args.page, dpi=args.dpi)
        print(json.dumps({"status": "ok", **info}, ensure_ascii=False))


if __name__ == "__main__":
    main()
