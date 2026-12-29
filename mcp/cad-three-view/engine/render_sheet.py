"""Export one mm-based DXF modelspace sheet at the nominated physical scale."""

import math
import random
from collections import defaultdict
from pathlib import Path

import ezdxf
import pymupdf as fitz
from ezdxf.addons.drawing import (
    Frontend,
    RenderContext,
    config,
    layout,
    pymupdf,
    recorder,
)
from ezdxf.fonts import fonts
from ezdxf.math import Matrix44

PT_PER_MM = 72 / 25.4


def _frame_readback(page, paper_height, frame_mm):
    """Match all four edges in the written PDF in physical page coordinates."""
    segments = []
    for path in page.get_drawings():
        if "s" not in path["type"]:
            continue
        for item in path["items"]:
            if item[0] == "l":
                segments.append((item[1], item[2]))
            elif item[0] == "re":
                rect = item[1]
                corners = [rect.tl, rect.tr, rect.br, rect.bl]
                segments.extend(zip(corners, corners[1:] + corners[:1], strict=True))
            elif item[0] == "qu":
                quad = item[1]
                corners = [quad.ul, quad.ur, quad.lr, quad.ll]
                segments.extend(zip(corners, corners[1:] + corners[:1], strict=True))
    left, bottom, right, top = frame_mm
    corners = [(left, top), (right, top), (right, bottom), (left, bottom)]
    corners = [fitz.Point(x * PT_PER_MM, (paper_height - y) * PT_PER_MM) for x, y in corners]
    actual = []
    for a, b in zip(corners, corners[1:] + corners[:1], strict=True):
        best = min(
            (max(abs(a - p), abs(b - q)), abs(p - q))
            for pair in segments for p, q in (pair, pair[::-1])
        )
        if best[0] > 0.02 * PT_PER_MM:
            raise ValueError(f"Projected frame edge {a}, {b} is absent in the PDF: {best}")
        actual.append(round(best[1] / PT_PER_MM, 5))
    return actual


def _text_fonts(doc):
    chars = defaultdict(set)
    for entity in doc.modelspace().query("TEXT MTEXT"):
        for character in entity.plain_text():
            if not character.isspace():
                chars[entity.dxf.style].add(character)
    result = {}
    for name, required in chars.items():
        font_name = doc.styles.get(name).dxf.font
        face = fonts.get_font_face(font_name)
        font_file = fonts.find_font_file_name(face)
        glyphs = fonts.font_manager.get_ttf_font(font_file).getBestCmap()
        missing = sorted(c for c in required if ord(c) not in glyphs)
        if missing:
            raise ValueError(f"Missing drawing glyphs in {name}/{font_file}: {''.join(missing)}")
        result[name] = {"font": font_file, "distinct_glyphs_checked": len(required)}
    return result


def _sheet_dimensions(source, left, bottom, right, top):
    """Record the visible strings in the DXF's dimension graphics for this sheet."""
    result = []
    for dim in source.modelspace().query("DIMENSION"):
        shown = []
        for entity in dim.virtual_entities():
            if entity.dxftype() not in {"TEXT", "MTEXT"}:
                continue
            pos = entity.dxf.insert
            if left <= pos.x <= right and bottom <= pos.y <= top:
                shown.append(entity.plain_text())
        if shown:
            measured = dim.get_measurement()
            result.append({"handle": dim.dxf.handle, "measurement": float(measured),
                           "cad_display": shown})
    return result


def render_sheet(dxf_path, pdf_path, png_path, paper_width, paper_height,
                 scale, frame_mm, *, origin_mm=(0.0, 0.0)):
    """Render origin_mm (model mm) at paper bottom left, with scale paper mm/model mm.

    frame_mm is the expected inner frame (left,bottom,right,top) in paper mm.
    Text/linework and DIMENSION graphics come directly from the saved DXF.
    """
    if min(paper_width, paper_height, scale) <= 0:
        raise ValueError("Paper dimensions and model-to-paper scale must be positive")
    source = ezdxf.readfile(dxf_path)
    if source.units != 4:
        raise ValueError("Expected source drawing units in millimeters")
    fonts_used = _text_fonts(source)
    recorded = recorder.Recorder()
    options = config.Configuration(
        background_policy=config.BackgroundPolicy.WHITE,
        color_policy=config.ColorPolicy.BLACK,
        lineweight_scaling=1.0,
        max_flattening_distance=min(0.005, 0.02 / scale),
    )
    # ezdxf jitters hatch origins to avoid polygon vertices. Keep that jitter repeatable
    # within the isolated drawing job and leave the caller's random stream unchanged.
    frontend = Frontend(RenderContext(source), recorded, config=options)
    state = random.getstate()
    try:
        random.seed(0)
        frontend.draw_layout(source.modelspace())
    finally:
        random.setstate(state)
    page = layout.Page(paper_width, paper_height, layout.Units.mm)
    backend = pymupdf.PyMuPdfRenderBackend(page, layout.Settings(output_layers=True))
    width_pt, height_pt = paper_width * PT_PER_MM, paper_height * PT_PER_MM
    # The backend normally rounds each sheet dimension down to an integer point.
    # Create its shape on the exact paper rectangle before recording any path.
    backend.page.set_mediabox(fitz.Rect(0, 0, width_pt, height_pt))
    backend.page_width_in_pt, backend.page_height_in_pt = width_pt, height_pt
    backend.content_shape = backend.page.new_shape()
    points_per_model_mm = scale * PT_PER_MM
    player = recorded.player()
    ox, oy = origin_mm
    xmax = ox + paper_width / scale
    ymax = oy + paper_height / scale
    player.crop_rect((ox, oy), (xmax, ymax), distance=0.005 / scale)
    player.transform(Matrix44.translate(-ox, -oy, 0)
                     @ Matrix44.scale(points_per_model_mm, -points_per_model_mm, 1)
                     @ Matrix44.translate(0, height_pt, 0))
    player.replay(backend)
    pdf_path, png_path = Path(pdf_path), Path(png_path)
    pdf_path.parent.mkdir(exist_ok=True, parents=True)
    png_path.parent.mkdir(exist_ok=True, parents=True)
    try:
        backend.doc.save(pdf_path, garbage=4, deflate=True, use_objstms=1, compression_effort=100)
    finally:
        backend.doc.close()
    with fitz.open(pdf_path) as checked:
        printed = checked[0]
        actual = [value / PT_PER_MM for value in (printed.rect.width, printed.rect.height)]
        if not all(math.isclose(a, b, abs_tol=0.001) for a, b in zip(actual, (paper_width, paper_height), strict=True)):
            raise ValueError(f"Incorrect PDF paper dimensions: {actual}")
        edges = _frame_readback(printed, paper_height, frame_mm)
        # BLACK linework on WHITE paper has identical channels. Preserve RGB for embedded images.
        space = fitz.csRGB if printed.get_images() else fitz.csGRAY
        pixmap = printed.get_pixmap(dpi=180, colorspace=space, alpha=False)
        # Encode the same samples twice. Filtered Deflate wins on most line drawings.
        png_path.write_bytes(min(pixmap.tobytes("png"), pixmap.pil_tobytes("PNG", optimize=True), key=len))
    return {"paper_mm": actual, "paper_mm_per_model_mm": scale, "origin_model_mm": [ox, oy],
            "pdf_frame_verified": True, "dxf_dimensions": _sheet_dimensions(source, ox, oy, xmax, ymax),
            "frame_mm_left_bottom_right_top": list(frame_mm), "pdf_frame_edge_lengths_mm": edges,
            "cjk_font_readback": fonts_used, "png_dpi": 180}


def main():
    import argparse
    import json
    import tempfile

    parser = argparse.ArgumentParser(description="按指定纸面和固定比例渲染已排版的毫米 DXF")
    parser.add_argument("dxf", type=Path)
    parser.add_argument("output_directory", type=Path, help="新的输出目录")
    parser.add_argument("--paper-mm", required=True, type=float, nargs=2, metavar=("W", "H"))
    parser.add_argument("--scale", required=True, type=float, help="纸上毫米 / 模型毫米")
    parser.add_argument("--frame-mm", required=True, type=float, nargs=4, metavar=("L", "B", "R", "T"))
    parser.add_argument("--origin-model-mm", type=float, nargs=2, default=(0.0, 0.0), metavar=("X", "Y"))
    options = parser.parse_args()
    source = options.dxf.resolve()
    target = options.output_directory.resolve()
    if not source.is_file() or source.suffix.lower() != ".dxf" or target.exists():
        parser.error("请输入现有的 DXF 文件及新的输出目录。")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        result = Path(temp) / "result"
        result.mkdir()
        info = render_sheet(source, result / "sheet.pdf", result / "sheet.png", *options.paper_mm,
                            options.scale, options.frame_mm, origin_mm=options.origin_model_mm)
        (result / "render.json").write_text(json.dumps(info, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        result.rename(target)
    print(target)


if __name__ == "__main__":
    main()
