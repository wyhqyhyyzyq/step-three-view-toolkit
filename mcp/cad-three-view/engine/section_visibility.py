"""Visibility of cut solids and ordinary views. Preserve projection handles for dimension checks."""

from math import isclose

from annotation import TOL
from ezdxf.math import Vec2, Vec3
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_SOLID
from project_step import draw_curve, projected_curves, shapes
from section_choice import match, pair_in_section, source_walls


def bore_proofs(cut, edges, faces, axial=False):
    """Certify each bore independently, including unlabelled members of a pattern."""
    o, x, y = cut.origin, cut.x, cut.y
    if axial:
        x, y = y, x
        edges = [(h, Vec2(a.y, a.x), Vec2(b.y, b.x)) for h, a, b in edges]
    proofs = []
    for row in cut.features:
        proof = prove_bore(edges, faces, row, o, x, y)
        if proof:
            proofs.append(proof[0])
    return proofs


def prove_bore(edges, faces, row, o, x, y):
    """Return the full section record and its matched main walls in the bore frame."""
    p = row["parameters"]
    pos = Vec3(p["location"]) - o
    delta = abs(pos.dot(x.cross(y)))
    if delta > TOL or Vec3(p["axis"]).cross(y).magnitude > TOL:
        return None
    parts = []
    simple = p["bottom"] in ("flat", "through") and not any(
        p.get(k) for k in ("csink", "spotface", "far_steps")
    )
    for part in filter(None, (p.get("cbore"), p)):
        result = match(edges, faces, row, o, x, y, part["diameter"])
        if not result and part is p and parts:
            # A conical transition can separate two coaxial straight portions.
            # Certify the second wall only on its own named faces. Do not
            # infer the shoulder depth or suppress the intervening lines.
            pair = pair_in_section(edges, 0, pos.dot(x), part["diameter"])
            walls = pair and source_walls(faces, pair, o, x, y, pos.dot(x), part["diameter"])
            if walls and set(walls).issubset(p.get("bore_faces", [])):
                result = pair, walls[0], None
                simple = False
        if not result:
            return None
        pair, cylinder, hint = result
        center = o + x * pos.dot(x)
        if hint and not hint["dimensioned_depth"]:
            simple = False  # Intersections may interrupt a wall in another projection.
        parts.append(
            {
                "cylinder_face": cylinder,
                "walls": [wall[0] for wall in pair],
                "diameter_mm": abs(pair[1][1].x - pair[0][1].x),
                "ends_3d": [list(center + y * pt.y) for pt in pair[0][1:]],
            }
        )
        for key in ("diameter_hint_mm", "depth_hint_mm"):
            if key in part:
                parts[-1][key] = part[key]
    return {"hole": row["id"], "axis_offset_mm": delta, "parts": parts, "simple": simple}, result


def uncovered(a, b, spans):
    """Subtract only collinear coverage. A crossing or a near parallel is not a match."""
    length = (b - a).magnitude
    if length <= TOL:
        return []
    u = (b - a) / length
    covered = []
    for c, d in spans:
        if max(abs(u.det(p - a)) for p in (c, d)) <= TOL:
            lo, hi = sorted(u.dot(p - a) for p in (c, d))
            if hi > 0 and lo < length:
                covered.append((lo, hi))
    free = []
    at = 0.0
    for lo, hi in sorted(covered):
        if lo > at + TOL:
            free.append((a + u * at, a + u * lo))
        at = max(at, hi)
    if length > at + TOL:
        free.append((a + u * at, b))
    return free


def retained_edges(shape, cut, size):
    """Remove the near half in 3D. Only the visible edges of the remainder belong behind a cut."""
    o, x, y = cut.origin, cut.x, cut.y
    n = x.cross(y)
    corner = o - (x + y + n) * size
    box = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*n), gp_Dir(*x)), 2 * size, 2 * size, size)
    kept = BRepAlgoAPI_Common(shape, box.Shape())
    if (
        not kept.IsDone()
        or not shapes(kept.Shape(), TopAbs_SOLID)
        or not BRepCheck_Analyzer(kept.Shape()).IsValid()
    ):
        raise ValueError("剖切后实体无效")
    origin = Vec2(o.dot(x), o.dot(y))
    curves = projected_curves(kept.Shape(), tuple(n), tuple(x))["visible"]
    if not curves:
        raise ValueError("剖切后未取得可见轮廓")
    for c in curves:
        if "points" in c:
            c["points"] = [Vec2(p) - origin for p in c["points"]]
        else:
            c["center"] = Vec2(c["center"]) - origin
    return curves


def same_round(a, b):
    if a["type"] not in ("circle", "arc") or b["type"] not in ("circle", "arc"):
        return False
    if Vec2(a["center"]).distance(b["center"]) > TOL or abs(a["radius"] - b["radius"]) > TOL:
        return False
    return b["type"] == "circle" or (
        a["type"] == "arc"
        and all(
            isclose((a[k] - b[k] + 180) % 360, 180, abs_tol=1e-7, rel_tol=0)
            for k in ("start_angle", "end_angle")
        )
    )


def rear_curves(cut, edges):
    """Plan the noncoincident part of the retained projection before emitting DXF."""
    spans = [(a, b) for _, a, b in edges]
    arcs = []
    for region in cut.regions:
        for ring in (region.rim, *region.voids):
            for kind, *data in ring.segments:
                if kind in ("circle", "arc"):
                    arc = {"type": kind, "center": data[0], "radius": data[1]}
                    if kind == "arc":
                        arc.update(start_angle=data[2], end_angle=data[3])
                    arcs.append(arc)
    for c in cut.rear:
        if c["type"] == "line":
            for a, b in uncovered(*c["points"], spans):
                yield {"type": "line", "points": (a, b)}
                spans.append((a, b))
        elif not any(same_round(c, other) for other in arcs):
            yield c
            arcs.append(c)


def draw_rear(model, curves, offset):
    handles = []
    for curve in curves:
        edge = draw_curve(model, curve, "SECTION")
        edge.translate(*offset, 0)
        handles.append(edge.dxf.handle)
    return handles


def verify_rear(doc, handles, expected, offset):
    """Compare saved primitives to the projected spans, including intersection samples."""
    if len(handles) != len(expected):
        raise ValueError("剖视后方可见边数量不符。")
    for handle, curve in zip(handles, expected, strict=True):
        edge = doc.entitydb.get(handle)
        kind = curve["type"]
        if (edge is None or edge.dxftype() != ("LWPOLYLINE" if kind == "polyline" else kind.upper())
                or edge.dxf.invisible or edge.dxf.linetype.upper() != "BYLAYER"):
            raise ValueError("剖视后方可见边丢失或线型不符。")
        if kind == "polyline" and (edge.closed or edge.has_arc):
            raise ValueError("剖视后方投影折线出现额外闭合边或圆弧。")
        if "points" in curve:
            pts = [edge.dxf.start, edge.dxf.end] if kind == "line" else list(edge.vertices())
            if len(pts) != len(curve["points"]) or any(
                Vec2(p).distance(q + offset) > TOL for p, q in zip(pts, curve["points"], strict=True)
            ):
                raise ValueError("剖视后方可见边与保留实体投影不符。")
        else:
            saved = {"type": kind, "center": Vec2(edge.dxf.center) - offset, "radius": edge.dxf.radius}
            if kind == "arc":
                saved.update(start_angle=edge.dxf.start_angle, end_angle=edge.dxf.end_angle)
            if not same_round(curve, saved):
                raise ValueError("剖视后方可见圆弧与保留实体投影不符。")


def side_profile(view, proof):
    """Only simplify a side projection with a proven pair of parallel walls."""
    normal = Vec3(view.geo["normal_toward_viewer"])
    spans = []
    for part in proof.get("parts", [proof]):
        p, q = map(Vec3, part["ends_3d"])
        if abs((p - q).dot(normal)) > TOL:
            return []
        a, b = view.point(p) - view.origin, view.point(q) - view.origin
        if "slot" in part:
            tilt = abs(normal.dot(part["length_direction"]))
            if TOL < tilt < 1 - TOL:
                return []
            span = part["length_mm"] if tilt <= TOL else part["width_mm"]
        else:
            span = part["diameter_mm"]
        r = (b - a).orthogonal().normalize(span / 2)
        spans.extend(((a - r, b - r), (a + r, b + r), (a - r, a + r), (b - r, b + r)))
    return spans


def end_profile(view, proof):
    """An end-on hidden rim may be omitted only for its own measured wall."""
    for part in proof["parts"]:
        a, b = map(Vec3, part["ends_3d"])
        if view.point(a).distance(view.point(b)) <= TOL:
            yield {"type": "circle", "center": view.point(a) - view.origin, "radius": part["diameter_mm"] / 2}


def simplify(select, sections, *, single):
    """Hide redundant ink on the finished sheet, retaining the original DXF witnesses."""
    doc = select.doc
    omitted = {}
    total = 0
    for view in select.views.values():
        if not hasattr(view, "geo"):
            continue
        visible = view.geo["visible"]
        hidden = view.geo["hidden"]
        total += len(hidden)
        if not single:
            continue
        lines = [tuple(map(Vec2, c["points"])) for c in visible if c["type"] == "line"]
        all_lines = lines + [tuple(map(Vec2, c["points"])) for c in hidden if c["type"] == "line"]
        rounds = [c for c in visible if c["type"] in ("circle", "arc")]
        profiles = []
        rims = []
        tube = None
        for s in sections:
            if s["kind"] == "removed_section":
                continue
            if s.get("tube_profile"):
                if view.name == "front":
                    tube = s["id"]
                continue
            for proof in [*s["bores"], *s.get("slots", [])]:
                if not proof.get("simple", True):
                    continue
                spans = side_profile(view, proof)
                if not spans and "hole" in proof:
                    rims.extend((s["id"], proof["hole"], c) for c in end_profile(view, proof))
                # Preserve both sides at a junction. A split tangent may be the
                # only evidence in this projection of an intersecting passage.
                if spans and all(
                    not uncovered(a, b, all_lines) for i, (a, b) in enumerate(spans) if i % 4 < 2
                ):
                    profiles.append((s["id"], proof.get("hole") or proof["slot"], spans))
        kept = []
        for curve in hidden:
            why = None
            if curve["type"] == "line":
                a, b = map(Vec2, curve["points"])
                if not uncovered(a, b, lines):
                    why = "visible"
                elif not uncovered(a, b, kept):
                    why = "duplicate"
                else:
                    for code, hole, spans in profiles:
                        if not uncovered(a, b, spans):
                            why = f"{code}/{hole}"
                            break
                if not why:
                    kept.append((a, b))
            elif any(same_round(curve, c) for c in rounds):
                why = "visible"
            elif curve["type"] == "circle":
                why = next((f"{code}/{hole}" for code, hole, c in rims if same_round(curve, c)), None)
            if not why and tube:
                why = tube + "/tube_profile"
            if why:
                omitted[curve["dxf_handle"]] = why
    if omitted:
        layer = doc.layers.new(
            "HIDDEN_REF", dxfattribs={"plot": 0, "linetype": "GBT_HIDDEN", "lineweight": 25}
        )
        layer.off()
        for handle in omitted:
            doc.entitydb[handle].dxf.layer = layer.dxf.name
    return {"original": total, "kept": total - len(omitted), "omitted": omitted}


def verify_walls(doc, section):
    """Reproject the measured axis endpoints. Both saved walls must straddle that exact axis."""
    o = Vec3(section["origin_3d"])
    x, y = Vec3(section["screen_right"]), Vec3(section["screen_up"])
    offset = Vec2(section["offset_mm"])
    normal = x.cross(y)
    if normal.distance(section["normal_toward_viewer"]) > TOL:
        raise ValueError("剖面视向与投影基不一致。")
    for bore in [*section["bores"], *section.get("slots", [])]:
        for part in bore.get("parts", [bore]):
            ends = [Vec3(p) - o for p in part["ends_3d"]]
            if max(abs(t.dot(normal)) for t in ends) > TOL or bore.get("axis_offset_mm", 0) > TOL:
                raise ValueError("剖切面未通过孔轴。")
            a, b = [offset + Vec2(p.dot(x), p.dot(y)) for p in ends]
            span = part["span_mm"] if "slot" in part else part["diameter_mm"]
            radius = (b - a).orthogonal().normalize(span / 2)
            shifts = set()
            for h in part["walls"]:
                wall = doc.entitydb[h]
                if h not in section["outline"] or wall.dxftype() != "LINE":
                    raise ValueError("孔壁必须引用截交直线。")
                for sign in (-1, 1):
                    p, q = a + radius * sign, b + radius * sign
                    u, v = Vec2(wall.dxf.start), Vec2(wall.dxf.end)
                    if min(max(u.distance(p), v.distance(q)), max(v.distance(p), u.distance(q))) <= TOL:
                        shifts.add(sign)
            if shifts != {-1, 1}:
                raise ValueError("断面两侧孔壁或孔深与模型不符。")


def verify_visibility(doc, views, report, sections):
    """Recheck the off layer, all surviving projection handles, cut marks and wall references."""
    hidden = report["omitted"]
    if hidden:
        layer = doc.layers.get("HIDDEN_REF")
        if not layer.is_off() or layer.dxf.plot:
            raise ValueError("参考虚线仍可见或可打印。")
    required = {"HIDDEN", "OUTLINE"}
    for section in sections:
        required.update(("HATCH", "SECTION", "BREAK" if section["kind"] == "local_section" else "CUT"))
    if any(doc.layers.get(k).is_off() or not doc.layers.get(k).dxf.plot for k in required):
        raise ValueError("投影或剖视必要图层被关闭。")
    for view in views.values():
        if not hasattr(view, "geo"):
            continue
        for k, layer in (("visible", "OUTLINE"), ("hidden", "HIDDEN")):
            for c in view.geo[k]:
                h = c["dxf_handle"]
                expected = "HIDDEN_REF" if k == "hidden" and h in hidden else layer
                if doc.entitydb[h].dxf.layer != expected:
                    raise ValueError(f"投影边 {h} 可见性与核查记录不符。")
    for s in sections:
        if s["kind"] not in ("section_view", "local_section"):
            raise ValueError("缺少保留实体投影，不能按完整剖视图验收。")
        verify_walls(doc, s)
        section_view = views.get("section_" + s["id"][0])
        if section_view is not None:
            verify_rear(doc, s["rear_visible"], section_view.rear_curves, section_view.origin)
        for h in s["outline"] + s.get("rear_visible", []):
            if h not in doc.entitydb or doc.entitydb[h].dxf.layer != "SECTION":
                raise ValueError("剖视可见轮廓缺失。")
        parent = views[s["parent"]]
        if s["kind"] == "local_section":
            if parent.point(s["origin_3d"]).distance(s["offset_mm"]) > TOL:
                raise ValueError("局部剖视与原视图未对正。")
            axes = [
                (Vec2(e.dxf.start), Vec2(e.dxf.end))
                for e in doc.modelspace().query("LINE")
                if e.dxf.layer == "CENTER"
            ]
            if uncovered(*map(Vec2, s["axis_mm"]), axes):
                raise ValueError("局部剖视缺少贯穿孔壁全长的轴线。")
            boundary = {tuple(v[:2]) for h in s["hatches"] for p in doc.entitydb[h].paths for v in p.vertices}
            for h in s["breaks"]:
                wave = doc.entitydb[h]
                if wave.dxf.layer != "BREAK" or any(
                    min(Vec2(pt).distance(q) for q in boundary) > TOL for pt in wave.vertices()
                ):
                    raise ValueError("局部剖视分界线未贴合剖面。")
            continue
        j = int(s["vertical"])
        at = parent.point(s["origin_3d"])[1 - j]
        if doc.entitydb[s["caption"]].dxf.text != s["id"].replace("-", "—"):
            raise ValueError("剖视代号与剖切标记不符。")
        direction = parent.geo["screen_right" if j else "screen_up"]
        if Vec3(s["normal_toward_viewer"]).dot(direction) > -1 + TOL:
            raise ValueError("剖视观察方向与箭头不符。")
        for handles, side, station, distance in zip(
            s["cut_marks"], (-1, 1), (parent.lo[j], parent.hi[j]), s["mark_setback_mm"], strict=True
        ):
            mark, arrow, tip, letter = (doc.entitydb[h] for h in handles)
            if (
                letter.dxf.text != s["id"][0]
                or any(e.dxf.layer != "CUT" for e in (mark, arrow, tip))
                or abs(arrow.dxf.end[j] - station - side * distance / parent.scale) > TOL
                or max(abs(p[1 - j] - at) for p in (mark.dxf.start, mark.dxf.end, arrow.dxf.end)) > TOL
                or abs(arrow.dxf.start[j] - arrow.dxf.end[j]) > TOL
                or arrow.dxf.start[1 - j] >= at
                or tip.dxf.vtx0.distance(arrow.dxf.end) > TOL
                or max(abs(at - v[1 - j] - 4 / parent.scale) for v in (tip.dxf.vtx1, tip.dxf.vtx2)) > TOL
            ):
                raise ValueError("剖切位置、方向或字母错误。")
