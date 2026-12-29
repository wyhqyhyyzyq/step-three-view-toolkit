"""Place OCCT projections on a common first-angle sheet and retain DXF witnesses."""
import hashlib
import json
import math
import sys
from pathlib import Path

import ezdxf
from annotation import create, verify
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment
from project_step import project, view_directions
from render_sheet import render_sheet

PAPER = (420.0, 297.0)
FRAME = (25.0, 10.0, 410.0, 287.0)
NATIVE_REVIEW = "AutoCAD 原生界面及尺寸对源 STEP 的动态关联未验证。"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drawing_scale(limit):
    exponent = math.floor(math.log10(limit))
    return max(v * 10 ** e for e in (exponent - 1, exponent) for v in (1, 2, 5)
               if v * 10 ** e <= limit)


def print_check(source, stage, paper, scale, frame, origin=(0, 0)):
    if not all(math.isfinite(x) for x in (*paper, scale, *frame, *origin)) or not (
            0 <= frame[0] < frame[2] <= paper[0] and 0 <= frame[1] < frame[3] <= paper[1]):
        raise ValueError("纸幅或内框纸面坐标无效。")
    info = render_sheet(source, stage / "sheet.pdf", stage / "sheet.png", *paper,
                        scale, frame, origin_mm=origin)
    write(stage / "render.json", info)
    return info


def make_sheet(stage, geometry, *, auto=False, section=False):
    doc = ezdxf.readfile(stage / "projection.dxf")
    model = doc.modelspace()
    bounds, entries = {}, {}
    for name, view in geometry["views"].items():
        edges = [doc.entitydb[c["dxf_handle"]] for k in ("hidden", "visible") for c in view[k]]
        entries[name] = edges
        box = bbox.extents(edges)
        ox, oy = view["dxf_offset_mm"]
        bounds[name] = (box.extmin.x - ox, box.extmin.y - oy, box.extmax.x - ox, box.extmax.y - oy)

    f, t, l = (bounds[k] for k in ("front", "top", "left"))
    xmin, xmax = min(f[0], t[0]), max(f[2], t[2])
    ymin, ymax = min(f[1], l[1]), max(f[3], l[3])
    spans = [(171.0, xmax-xmin), (98.0, l[2]-l[0]), (61.0, ymax-ymin), (59.0, t[3]-t[1])]
    if auto:
        spans = [(143 if section else 160, xmax-xmin), (112, l[2]-l[0]), (76, ymax-ymin), (54, t[3]-t[1])]
    scale = drawing_scale(min(room / size for room, size in spans if size > 1e-10))
    shared_x = 139.0 - scale * (xmin+xmax)/2
    shared_y = (196.0 if auto else 204.0) - scale * (ymin+ymax)/2
    origins = {"front": (shared_x, shared_y),
               "top": (shared_x, (87.0 if auto else 101.0) - scale*(t[1]+t[3])/2),
               "left": (321.0 - scale*(l[0]+l[2])/2, shared_y)}
    for name, group in entries.items():
        ox, oy = geometry["views"][name]["dxf_offset_mm"]
        px, py = origins[name]
        for e in group:
            e.translate(px/scale - ox, py/scale - oy, 0)
            if e.dxf.layer == "HIDDEN":
                e.dxf.ltscale = 1/scale

    for name, width in (("FRAME",50), ("TEXT",25), ("DIM",25), ("CENTER",18)):
        doc.layers.new(name, dxfattribs={"lineweight":width, "color":7})
    doc.styles.new("CN", dxfattribs={"font":"simfang.ttf"})
    doc.styles.new("NUM", dxfattribs={"font":"arial.ttf"})
    doc.dimstyles.new("GBT", dxfattribs={"dimscale":1/scale, "dimlfac":1, "dimtxt":3.5,
        "dimasz":4, "dimdec":2, "dimzin":0, "dimdsep":46, "dimgap":0.8, "dimexo":0.8,
        "dimexe":1.5, "dimtad":1, "dimlwd":25, "dimlwe":25, "dimtxsty":"NUM"})

    def point(x, y):
        return x/scale, y/scale

    def line(x, y, X, Y, layer="TEXT"):
        model.add_line(point(x,y), point(X,Y), dxfattribs={"layer":layer})

    def label(value, x, y, height=3.5, align=TextEntityAlignment.MIDDLE_LEFT, style="CN"):
        return model.add_text(value, dxfattribs={"layer":"TEXT","height":height/scale,"style":style}).set_placement(
            point(x,y), align=align)

    a,b,c,d = FRAME
    model.add_lwpolyline([point(a,b),point(c,b),point(c,d),point(a,d)],close=True,dxfattribs={"layer":"FRAME"})
    line(a,267,c,267)
    line(a,43,c,43)
    label("机械零件三视图",33,277,5)
    label("第一角投影",401,277,4,TextEntityAlignment.MIDDLE_RIGHT)
    label("主视图",139,257 if auto else 250,4,TextEntityAlignment.MIDDLE_CENTER)
    label("左视图",321,257 if auto else 250,4,TextEntityAlignment.MIDDLE_CENTER)
    label("俯视图",139,129 if auto else 148,4,TextEntityAlignment.MIDDLE_CENTER)
    volume = geometry["net_volume_mm3"]
    if volume is None:
        label("装配净体积待核",33,31)
    else:
        # FangSong on Windows lacks the superscript 3. Keep the unit on the numeric style.
        label(f"V = {volume:.2f} mm³",33,31,4,style="NUM")
    ratio = f"{scale:g}:1" if scale >= 1 else f"1:{1/scale:g}"
    label(f"比例 {ratio}    单位 mm",219,31,4)
    label("A3",401,31,4,TextEntityAlignment.MIDDLE_RIGHT)
    label(f"模型 SHA-256  {geometry['sha256'][:16]}",33,18,3)
    label("审图用",401,18,3,TextEntityAlignment.MIDDLE_RIGHT)
    if auto:
        label("自动标注   待复核",219,18,3)
        doc.linetypes.new("GBT_CENTER", dxfattribs={"pattern":[15.,10.,-2.,1.,-2.]})
        doc.layers.get("CENTER").dxf.linetype="GBT_CENTER"
        if geometry.get("path"):
            label(f"L_c = {geometry['path']['length_mm']:.2f} mm",129,31,4,style="NUM")
    doc.saveas(stage/"sheet.dxf")
    data = {"scale":scale, "paper_mm":PAPER, "frame_mm":FRAME, "view_origins_paper_mm":origins,
            "geometry_sha256":digest(stage/"geometry.json"),"sheet_sha256":digest(stage/"sheet.dxf"),
            "source_sha256":geometry["sha256"]}
    write(stage/"sheet_data.json", data)
    return data


def project_job(request, stage):
    project(Path(request["source"]), stage, view_directions(request["front"], request["right"]))
    geometry = read(stage/"geometry.json")
    sheet = make_sheet(stage, geometry)
    print_check(stage/"sheet.dxf", stage, PAPER, sheet["scale"], FRAME)
    return {"source":geometry["source"],"source_sha256":geometry["sha256"],"source_length_units":geometry["source_length_units"],
            "solid_count":geometry["solid_count"],"net_volume_mm3":geometry["net_volume_mm3"],
            "first_angle":True,"print_scale":sheet["scale"],"paper_mm":PAPER,
            "curve_counts":{name:{k:len(v[k]) for k in ("visible","hidden")} for name,v in geometry["views"].items()},
            "status":geometry["status"],"manual_review_required":True,"warnings":geometry["warnings"]}


def dimension_job(request, stage):
    base = Path(request["base"])
    meta = read(base/"sheet_data.json")
    if digest(base/"sheet.dxf") != meta["sheet_sha256"] or digest(base/"geometry.json") != meta["geometry_sha256"]:
        raise ValueError("底图或几何证据自投影后发生变化，请重新投影。")
    geo = read(base/"geometry.json")
    doc = ezdxf.readfile(base/"sheet.dxf")
    by_view = {k:{r["dxf_handle"] for r in v["visible"]} for k,v in geo["views"].items()}
    scale = meta["scale"]
    records = []
    for spec in request["dimensions"]:
        view, kind = spec["view"], spec["kind"]
        handles = by_view[view]
        a_id, b_id = spec["edge_a"].upper(), (spec.get("edge_b") or "").upper()
        if a_id not in handles or (kind not in ("diameter","radius") and b_id not in handles):
            raise ValueError(f"{view} 的可见边清单中找不到尺寸引用 {a_id} / {b_id}。")
        x,y = spec["paper_at_mm"]
        if not (FRAME[0] < x < FRAME[2] and FRAME[1] < y < FRAME[3]):
            raise ValueError("尺寸标注位置超出纸面内框。")
        if spec.get("text_at_mm") is not None:
            tx,ty=spec["text_at_mm"]
            if not (FRAME[0]<tx<FRAME[2] and FRAME[1]<ty<FRAME[3]):
                raise ValueError("尺寸文字中心超出纸面内框。")
        spec = {**spec, "edge_a":a_id, "edge_b":b_id or None}
        dim=create(doc,spec,scale)
        records.append({**spec,"dimension_handle":dim.dxf.handle})
    doc.saveas(stage/"sheet.dxf")
    checked = ezdxf.readfile(stage/"sheet.dxf")
    if checked.units != 4 or checked.audit().has_errors:
        raise ValueError("DXF 单位或实体回读失败。")
    for item in records:
        verify(checked,item)
    write(stage/"dimensions.json", {"source_sha256":geo["sha256"],"items":records})
    rendered = print_check(stage/"sheet.dxf", stage, PAPER, scale, FRAME)
    if len(rendered["dxf_dimensions"]) != len(records):
        raise ValueError("本页可见尺寸数目与已创建的尺寸对象不符。")
    return {"source_sha256":geo["sha256"],"net_volume_mm3":geo["net_volume_mm3"],"paper_mm":PAPER,
            "print_scale":scale,"dimension_count":len(records),"status":"review_required",
            "manual_review_required":True,"warnings":[NATIVE_REVIEW]}


def main():
    op, stage = sys.argv[1], Path(sys.argv[2])
    req = json.load(sys.stdin)
    if op == "auto":
        from automatic import auto_job
        summary = auto_job(req, stage)
    elif op == "projection":
        summary = project_job(req, stage)
    elif op == "dimensioned":
        summary = dimension_job(req, stage)
    elif op == "render":
        printed = print_check(Path(req["source"]),stage,req["paper"],req["scale"],req["frame"],req["origin"])
        summary = {"paper_mm":printed["paper_mm"],"print_scale":req["scale"],"pdf_frame_verified":True,
                   "dimension_count":len(printed["dxf_dimensions"]),"status":"review_required",
                   "manual_review_required":True,"warnings":[NATIVE_REVIEW]}
    else:
        raise ValueError("未知的几何任务。")
    write(stage/"result.json",summary)


if __name__ == "__main__":
    main()
