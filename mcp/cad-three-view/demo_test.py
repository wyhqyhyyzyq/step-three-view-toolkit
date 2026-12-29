"""Exercise the full MCP over real stdio on synthetic eccentric and dense hole fixtures."""
import argparse
import asyncio
import hashlib
import json
import math
import sys
from pathlib import Path


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def make_model(path):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    base = BRepPrimAPI_MakeBox(30.,20.,10.).Shape()
    hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(7.,4.,-1.),gp_Dir(0.,0.,1.)), 2.,12.).Shape()
    cut = BRepAlgoAPI_Cut(base,hole)
    cut.Build()
    assert cut.IsDone()
    writer = STEPControl_Writer()
    assert writer.Transfer(cut.Shape(), STEPControl_AsIs) == IFSelect_RetDone
    assert writer.Write(str(path)) == IFSelect_RetDone


async def check(root, libraries):
    from importlib.metadata import PackageNotFoundError, version

    try:
        ocp_version = version("cadquery-ocp-novtk")
    except PackageNotFoundError:
        ocp_version = version("cadquery-ocp")

    import ezdxf
    import pymupdf
    from ezdxf import bbox
    from mcp.client.stdio import stdio_client
    from test_models import box, cut, cylinder
    from test_models import save as write_step

    from mcp import ClientSession, StdioServerParameters

    flags = []
    for lib in libraries:
        flags.extend(["--python-libs", str(lib)])
    path = root/"eccentric-hole.step"
    make_model(path)
    pattern = root / "pattern.step"
    part = box(136, 121, 12)
    for i in range(12):
        part = cut(part, cylinder(18 + 7.5 * i, 15 + 7.5 * i, -1, 4.5, 14))
    write_step(part, pattern)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    exe = Path(__file__).resolve().with_name("server.py")
    transport = StdioServerParameters(command=sys.executable, args=["-B",str(exe),"--workspace",str(root),*flags],
                                      cwd=str(root), env={"PYTHONIOENCODING":"utf-8"})
    calls = []
    async with stdio_client(transport) as (r,w), ClientSession(r,w) as session:
        init = await session.initialize()
        names = sorted(t.name for t in (await session.list_tools()).tools)
        assert names == ["cad_auto_three_view", "cad_dimension_projection", "cad_hole_section",
                         "cad_project_step", "cad_projection_edges", "cad_render_sheet", "cad_review_features"]

        async def call(name, **args):
            reply = await session.call_tool(name,args)
            if reply.isError:
                raise RuntimeError(str(reply.content))
            calls.append(name)
            return reply.structuredContent or json.loads(reply.content[0].text)

        base = await call("cad_project_step",source=path.name)
        job = base["job"]
        assert base["source_sha256"] == digest and base["solid_count"] == 1
        theory = 6000.0 - 40.0*math.pi
        assert math.isclose(base["net_volume_mm3"],theory,abs_tol=1e-6)
        geo = read(root/base["files"]["geometry.json"])
        raw = ezdxf.readfile(root/base["files"]["projection.dxf"])
        assert not raw.audit().has_errors and raw.units == 4
        boxes = {}
        for view, (width,height) in {"front":(30,10),"top":(30,20),"left":(20,10)}.items():
            v = geo["views"][view]
            handles = [c["dxf_handle"] for k in ("visible","hidden") for c in v[k]]
            bounds = bbox.extents([raw.entitydb[h] for h in handles])
            assert abs(bounds.size.x-width)<1e-6 and abs(bounds.size.y-height)<1e-6
            boxes[view]=bounds
        assert boxes["front"].extmin.x == boxes["top"].extmin.x and boxes["front"].extmin.y == boxes["left"].extmin.y
        assert boxes["left"].extmin.x>boxes["front"].extmax.x and boxes["top"].extmax.y<boxes["front"].extmin.y
        left = geo["views"]["left"]
        assert left["normal_toward_viewer"] == [-1,0,0] and left["screen_right"] == [0,-1,0]
        hidden_x = {round(c["points"][0][0],5) for c in left["hidden"] if c["type"] == "line" and
                    abs(c["points"][0][0]-c["points"][1][0])<1e-6}
        assert {-2.,-6.}.issubset(hidden_x), hidden_x
        views={}
        for view in ("front","top","left"):
            response = await call("cad_projection_edges",job=job,view=view)
            assert response["total"]==len(response["edges"])
            views[view]=response
        first = await call("cad_projection_edges",job=job,view="top",offset=0,limit=1)
        assert first["next_offset"] == 1 and len(first["edges"]) == 1

        for kind in ("line", "circle", "arc"):
            filtered = [c for c in views["top"]["edges"] if c["type"] == kind]
            response = await call("cad_projection_edges", job=job, view="top", edge_type=kind,
                                  compact=True, limit=1)
            assert response["total"] == len(filtered)
            assert response["next_offset"] == (1 if len(filtered) > 1 else None)
            rows = [dict(zip(response["columns"][row[0]], row, strict=True)) for row in response["edges"]]
            assert rows == filtered[:1]

        def endpoint(view, xy):
            for c in views[view]["edges"]:
                if c["type"] == "line":
                    for k in ("start","end"):
                        if math.dist(c[k],xy)<1e-6:
                            return c["dxf_handle"],k
            raise ValueError(f"Missing witness {view}, {xy}")

        def paper(view,x,y,dx=0,dy=0):
            v=views[view]
            px,py=v["paper_origin_mm"]
            return [px+x*v["paper_mm_per_model_mm"]+dx,py+y*v["paper_mm_per_model_mm"]+dy]

        def linear(view, kind, a, b, pos):
            return {"view": view,"kind": kind,"edge_a": a[0],"point_a": a[1],"edge_b": b[0],"point_b": b[1],"paper_at_mm": pos}

        circle = next(c for c in views["top"]["edges"] if c["type"]=="circle" and
                      math.dist(c["center"],(7,4))<1e-6 and abs(c["radius"]-2)<1e-6)
        hole=(circle["dxf_handle"],"center")
        specs=[
          linear("front","horizontal",endpoint("front",(0,10)),endpoint("front",(30,10)),paper("front",15,10,0,13)),
          linear("front","vertical",endpoint("front",(0,0)),endpoint("front",(0,10)),paper("front",0,5,-14,0)),
          linear("top","vertical",endpoint("top",(0,0)),endpoint("top",(0,20)),paper("top",0,10,-22,0)),
          {"view": "top","kind": "diameter","edge_a": hole[0],"paper_at_mm": paper("top",7,4,62,38)},
          linear("top","horizontal",endpoint("top",(0,0)),hole,paper("top",3.5,0,0,-13)),
          linear("top","vertical",endpoint("top",(0,0)),hole,paper("top",0,2,-10,0)),
        ]
        # Offset the short vertical label beyond the witness, leaving the measurement intact.
        specs[-1]["text_at_mm"] = paper("top",0,4,-13,7)
        drawing = await call("cad_dimension_projection",job=job,dimensions=specs)
        ds = read(root/drawing["files"]["dimensions.json"])["items"]
        file = ezdxf.readfile(root/drawing["files"]["sheet.dxf"])
        assert file.units==4 and not file.audit().has_errors and len(file.modelspace().query("DIMENSION")) == 6
        for record,wanted in zip(ds,[30,10,20,4,7,4],strict=True):
            ent=file.entitydb[record["dimension_handle"]]
            assert ent.dxftype()=="DIMENSION" and abs(float(ent.get_measurement())-wanted)<1e-6
            assert any(f"{wanted:.2f}" in t for t in record["displayed"]),record["displayed"]
        expected_pdf = root/drawing["files"]["sheet.pdf"]
        printed = await call("cad_render_sheet",source=drawing["files"]["sheet.dxf"],paper_mm=[420,297],
                             scale=drawing["print_scale"],frame_mm=[25,10,410,287])
        assert printed["pdf_frame_verified"] and printed["dimension_count"]==6
        report=read(root/printed["files"]["render.json"])
        assert all(abs(a-b)<0.02 for a,b in zip(report["pdf_frame_edge_lengths_mm"],[385,277,385,277],strict=True))
        with pymupdf.open(expected_pdf) as pdf, pymupdf.open(root/printed["files"]["sheet.pdf"]) as second:
            assert pdf.page_count==1 and all(abs(a*25.4/72-b)<0.001 for a,b in zip((pdf[0].rect.width,pdf[0].rect.height),(420,297),strict=True))
            assert pdf[0].get_pixmap().samples == second[0].get_pixmap().samples
            # Measure a projected top-view circle in the rendered PDF, independently of the DXF.
            px,py=paper("top",7,4)
            w_expected = 4*drawing["print_scale"]
            matches=[]
            for d in pdf[0].get_drawings():
                rect=d["rect"]
                vals=[(rect.x0+rect.x1)*.5*25.4/72,297-(rect.y0+rect.y1)*.5*25.4/72,rect.width*25.4/72,rect.height*25.4/72]
                if max(abs(a-b) for a,b in zip(vals,[px,py,w_expected,w_expected],strict=True))<.04:
                    matches.append(vals)
            assert matches,"Offset bore in PDF did not match its calculated physical location and diameter."
        automatic = await call("cad_auto_three_view",source=path.name,mode="professional")
        review = read(root/automatic["files"]["review.json"])
        auto_dims = read(root/automatic["files"]["dimensions.json"])["items"]
        assert review["source_sha256"] == digest and not review["coverage_gaps"]
        assert review["manual_review_required"] and not review["model_association_verified"]
        assert all(info["ok"] for info in review["engines"].values()) and len(review["engines"]) == 2
        assert sorted(round(d["measured_mm"],6) for d in auto_dims) == [4,4,7,10,20,30]
        assert all(d["kind"]!="diameter" and d["points_verified"] for d in auto_dims)
        assert [(d["view"],d["displayed"]) for d in auto_dims if d.get("true_diameter")] == [("section_A",["Ø4.00"])]
        assert math.isclose(review["section"]["material_area_mm2"],260.,abs_tol=1e-6)
        assert set(review["by_view"])=={"front","top","left","section_A"}
        hole = await call("cad_review_features", job=automatic["job"], feature="holes/0")
        [record] = hole["items"]
        assert record["sections"][0]["proof"]["hole"] == "holes/0"
        assert any(d["displayed"] == ["Ø4.00"] for d in record["dimensions"])

        # The client supplies no view vectors, edge IDs, cut locations or sheet coordinates.
        short = await call("cad_auto_three_view", source=pattern.name, mode="professional", assist=True)
        parent = root / short["job"]
        checksums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in parent.iterdir()}
        full = read(parent / "result.json")
        assert "coverage_gaps" not in short and "unsectioned_holes" not in short
        assert short["first_unsectioned"] == full["unsectioned_holes"][0]
        assert short["detail_section_count"] > 0 and short["detail_dimension_count"] == 0
        assert short["status"] == "review_required" and short["manual_review_required"]
        assert sum(c["count"] for c in short["checks"].values()) == len(full["coverage_gaps"])
        assert short["warnings"] == full["warnings"]
        rows = await call("cad_review_features", job=short["job"], feature="holes", limit=2)
        assert rows["total"] == 12 and rows["next_offset"] == 2
        remaining = await call("cad_review_features", job=short["job"], feature="holes", check="section")
        assert {h["id"] for h in remaining["items"] if h.get("unsectioned")} == set(full["unsectioned_holes"])
        key = short["first_unsectioned"]
        [pending] = (await call("cad_review_features", job=short["job"], feature=key))["items"]
        assert pending["unsectioned"] and not pending.get("sections")
        assert any(d["displayed"] == ["12×Ø9.00"] for d in pending["dimensions"])
        extra = await call("cad_hole_section", source=pattern.name, job=short["job"], hole=key)
        detail = read(root / extra["files"]["review.json"])
        assert detail["parent_review_sha256"] == checksums["review.json"]
        assert extra["parent_gap_count"] == short["gap_count"]
        assert extra["parent_draft_state"] == short["draft_state"]
        assert extra["dxf_dimension_clearance_check"] == "not_applicable"
        assert extra["gap_count"] == len(detail["coverage_gaps"])
        assert detail["detail"]["holes"] == [key] and extra["dimension_count"] == 0
        assert detail["manual_review_required"] and not detail["model_association_verified"]
        [proof] = detail["detail"]["sections"][0]["bores"]
        assert proof["hole"] == key and proof["axis_offset_mm"] < 1e-6
        attachment = ezdxf.readfile(root / extra["files"]["detail.dxf"])
        assert not attachment.audit().has_errors
        assert all(attachment.entitydb[h].dxftype() == "LINE" for h in proof["parts"][0]["walls"])
        assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in parent.iterdir()} == checksums
        assert set(calls) == set(names)
        before = set(root.joinpath("output").iterdir())
        missing_dir = await session.call_tool("cad_auto_three_view",{"source":path.name,"front":[0,0,1]})
        assert missing_dir.isError
        wrong = await session.call_tool("cad_dimension_projection",{"job":job,"dimensions":[{**specs[3],"view":"front"}]})
        escaped = await session.call_tool("cad_project_step",{"source":"../outside.step"})
        assert wrong.isError and escaped.isError
        for tool, request in [
            ("cad_review_features", {"job": job}),
            ("cad_review_features", {"job": short["job"], "limit": 0}),
            ("cad_review_features", {"job": "../" + short["job"]}),
            ("cad_hole_section", {"source": path.name, "job": short["job"], "hole": key}),
            ("cad_hole_section", {"source": pattern.name, "job": short["job"], "hole": "holes/999"}),
        ]:
            assert (await session.call_tool(tool, request)).isError
        assert before == set(root.joinpath("output").iterdir())
        assert digest==hashlib.sha256(path.read_bytes()).hexdigest()
    evidence={"transport":"stdio","server":init.serverInfo.model_dump(by_alias=True),"protocol":init.protocolVersion,
              "mcp_sdk":version("mcp"),"ocp_distribution":ocp_version,"ezdxf":ezdxf.__version__,
              "pymupdf":pymupdf.VersionBind,"tools":names,"successful_calls":calls,"source_sha256":digest,
              "geometry":{"model_mm":[30,20,10],"bore_diameter_mm":4,"bore_center_xy_mm":[7,4],
                          "analytic_volume_mm3":theory,"measured_volume_mm3":base["net_volume_mm3"],
                          "left_hidden_bore_tangents_local_x_mm":[-6,-2],"aligned_first_angle_views":True},
              "paper_mm":[420,297],"print_scale":drawing["print_scale"],"bore_pdf_center_and_diameter_mm":matches[0],
              "dimension_values_mm":[v["measured_mm"] for v in ds],"dimension_display":[v["displayed"] for v in ds],
              "frame_edge_lengths_mm":report["pdf_frame_edge_lengths_mm"],"fresh_render_pixel_match":True,
              "invalid_reference_rejected":True,"source_unchanged":True,"outside_workspace_rejected":True,
              "auto_job":automatic["job"],"automatic":{"engines":review["engines"],"by_view":review["by_view"],
                  "cut_area_mm2":review["section"]["material_area_mm2"],"dimensions":[d["displayed"][0] for d in auto_dims]},
              "assisted_job":short["job"], "section_job":extra["job"], "parent_unchanged":True,
              "projection_job":job,"dimension_job":drawing["job"],"print_job":printed["job"],
              "status":"review_required","manual_review_required":True,"warnings":drawing["warnings"],
              "base_warnings":base["warnings"]}
    save(root/"verification.json",evidence)
    print(json.dumps({"tools":names,"volume":base["net_volume_mm3"],"dimensions":evidence["dimension_values_mm"],
                      "workspace":str(root),"preview":drawing["files"]["sheet.png"]}, ensure_ascii=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("运行自测时请启用断言，去掉 -O。")
    parser=argparse.ArgumentParser(description="离线自测：通过 MCP 构建偏心孔样件三视图")
    parser.add_argument("--workspace",required=True,type=Path,help="新的测试目录")
    parser.add_argument("--python-libs",type=Path,action="append",default=[])
    args=parser.parse_args()
    libs=[d.resolve(strict=True) for d in args.python_libs]
    sys.path[:0]=[str(d) for d in libs]
    root=args.workspace.resolve()
    root.mkdir(parents=True,exist_ok=False)
    asyncio.run(check(root,libs))
