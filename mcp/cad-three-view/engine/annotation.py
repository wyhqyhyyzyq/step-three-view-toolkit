"""Editable DXF dimensions with explicit geometry witnesses and post-save checks."""

from __future__ import annotations

import math
import re

from ezdxf.math import Vec2, Vec3

TOL = 1e-6
EXTREMA = {"east": 0, "north": 90, "west": 180, "south": 270}


def on_arc(edge, deg):
    if edge.dxftype() == "CIRCLE":
        return True
    start = edge.dxf.start_angle
    span = (edge.dxf.end_angle - start) % 360
    return (deg - start) % 360 <= span + 1e-7 or (start - deg) % 360 < 1e-7


def slot_semicircle(edge):
    """Compare the end of the sweep to a half-turn in model millimetres."""
    if edge.dxftype() != "ARC" or edge.dxf.radius <= TOL:
        return False
    sweep = (edge.dxf.end_angle - edge.dxf.start_angle) % 360
    return abs(math.radians(sweep - 180)) * edge.dxf.radius <= TOL


def witness(edge, which, pair=None):
    kind = edge.dxftype()
    if kind == "LWPOLYLINE" and isinstance(which, str) and which.startswith("vertex:"):
        index = which[7:]
        if index.isdecimal() and 0 <= int(index) < len(edge):
            return Vec2(edge[int(index)][:2])
    if kind in {"CIRCLE", "ARC"}:
        center = Vec2(edge.dxf.center)
        if which == "center":
            return center
        if which in EXTREMA and on_arc(edge, EXTREMA[which]):
            return center + Vec2.from_deg_angle(EXTREMA[which], edge.dxf.radius)
        if (
            which == "slot_center"
            and kind == "ARC"
            and pair is not None
            and pair.dxftype() == "ARC"
            and abs(pair.dxf.radius - edge.dxf.radius) < TOL
        ):
            return center.lerp(Vec2(pair.dxf.center))
    if which == "axis" and kind == "LINE" and edge.dxf.layer == "CENTER":
        return Vec2(edge.dxf.start).lerp(Vec2(edge.dxf.end))
    if which in {"start", "end"}:
        if kind == "LINE":
            return Vec2(edge.dxf.get(which))
        if kind == "ARC":
            return Vec2(edge.start_point if which == "start" else edge.end_point)
        if kind == "LWPOLYLINE":
            return Vec2(edge[0 if which == "start" else -1][:2])
    raise ValueError(f"{kind} 不支持所选参考点 {which}。")


def angle_rays(first, second, extend=False):
    if first.dxftype() != "LINE" or second.dxftype() != "LINE":
        raise ValueError("角度尺寸需要同一视图中两条相交直线。")
    a, b = (Vec2(first.dxf.get(k)) for k in ("start", "end"))
    c, d = (Vec2(second.dxf.get(k)) for k in ("start", "end"))
    for origin, end in ((a, b), (b, a)):
        for other, q in ((c, d), (d, c)):
            if origin.distance(other) < TOL:
                if min(origin.distance(end), origin.distance(q)) < TOL:
                    raise ValueError("角度尺寸不能引用退化直线。")
                p = end
                if extend:
                    # Anchor the extension at the theoretical corner, not a
                    # mirror of the entire adjacent edge beyond the sheet.
                    ray = (origin - end).normalize()
                    reach = (q - origin).dot(ray)
                    if reach <= TOL:
                        raise ValueError("倒角边未落在相邻边的正向延长线上。")
                    p = origin + ray * reach
                u, v = p - origin, q - origin
                if abs(u.normalize().det(v.normalize())) < 1e-8:
                    break
                if u.det(v) < 0:
                    return origin, q, p
                return origin, p, q
    raise ValueError("角度尺寸需要共用端点，且两条边不能平行。")


def support(doc, spec):
    def point(letter):
        edge = doc.entitydb[spec["edge_" + letter]]
        pair = doc.entitydb[spec["pair_" + letter]] if spec.get("pair_" + letter) else None
        return witness(edge, spec["point_" + letter], pair)

    a = doc.entitydb[spec["edge_a"]]
    kind = spec["kind"]
    if kind in ("diameter", "radius"):
        if spec.get("edge_b") or spec.get("point_a") or spec.get("point_b"):
            raise ValueError("径向尺寸只能引用一个完整圆或适用圆弧。")
        if kind == "diameter" and a.dxftype() != "CIRCLE":
            raise ValueError("直径只允许引用完整投影圆。")
        if kind == "radius" and a.dxftype() != "ARC":
            raise ValueError("半径只允许引用真实投影圆弧。")
        return [Vec2(a.dxf.center)], a.dxf.radius * (2 if kind == "diameter" else 1)
    if kind == "angular":
        if spec.get("point_a") or spec.get("point_b"):
            raise ValueError("角度引用两条相交直线，端点由几何确定。")
        o, p, q = angle_rays(a, doc.entitydb[spec["edge_b"]], spec.get("extension", False))
        return [o, p, q], math.degrees((p - o).angle_between(q - o))
    if kind not in ("horizontal", "vertical"):
        raise ValueError("标注类型无效。")
    p, q = point("a"), point("b")
    value = abs((q - p)[int(kind == "vertical")])
    if value < 1e-8:
        raise ValueError("两个落点在所选测量方向上重合。")
    return [p, q], value


def display_value(value):
    # Linear spans and angles are unsigned. Suppress transform noise only at ties.
    if halfway(value):
        return f"{(math.floor(value * 100) + 1) / 100:.2f}"
    return f"{value:.2f}"


# The witness resolver uses the same rounding rule as the DXF print block.
display_mm = display_value


def halfway(value):
    return abs(value * 100 % 1 - 0.5) < 1e-7


def decoration(spec):
    count = spec.get("count", 1)
    prefix = f"{count}×" if count > 1 else ""
    suffix = ""
    if spec.get("chamfer_edges"):
        prefix += "C"
    if spec.get("true_diameter"):
        prefix += "⌴Ø" if spec.get("counterbore") else "Ø"
    if spec.get("circle_span"):
        prefix += "Ø"
    if "depth_mm" in spec:
        suffix = " ↧ " + display_value(spec["depth_mm"])
    if spec.get("equally_spaced"):
        suffix += " EQS"
    if spec.get("pitch"):
        p = spec["pitch"]
        prefix, suffix = f"{p['intervals']}×{p['step_mm']:.2f}(=", ")"
    return prefix, suffix


def create(doc, spec, scale):
    points, value = support(doc, spec)
    m = doc.modelspace()
    kind = spec["kind"]
    at = Vec2(spec["paper_at_mm"]) / scale
    text_at = spec.get("text_at_mm")
    prefix, suffix = decoration(spec)
    # The editable <> is always the actual measured span.
    style = {
        "dimstyle": "GBT",
        "dxfattribs": {"layer": "DIM"},
        "text": prefix.replace("Ø", "%%c") + "<>" + suffix,
    }
    if kind in ("diameter", "radius", "angular") and text_at is not None:
        raise ValueError("仅线性尺寸可独立指定文字位置。")
    if kind in ("diameter", "radius"):
        edge = doc.entitydb[spec["edge_a"]]
        center = points[0]
        inward = spec.get("center_side", False)
        direction = center - at if inward else at - center
        if direction.magnitude < TOL or not on_arc(edge, direction.angle_deg):
            raise ValueError("径向引线未落在所选圆弧上。")
        if inward:
            if kind != "radius" or edge.dxftype() != "ARC":
                raise ValueError("圆心侧引线只能用于已核实的圆弧半径。")
            # A location passed to add_radius_dim would reverse the measured
            # point. Keep the arrow on this arc and set only the label side.
            obj = m.add_radius_dim(
                center=center, mpoint=center + direction.normalize(edge.dxf.radius),
                override={"dimtoh": 1, "dimtih": 1, "dimtmove": 2}, **style,
            )
            obj.user_location_override(at)
        else:
            fn = m.add_diameter_dim if kind == "diameter" else m.add_radius_dim
            obj = fn(
                center=center,
                radius=edge.dxf.radius,
                location=at,
                override={"dimtoh": 1, "dimtmove": 1},
                **style,
            )
    elif kind == "angular":
        o, p, q = points
        obj = m.add_angular_dim_3p(
            base=at,
            center=o,
            p1=p,
            p2=q,
            text_rotation=0,
            override={"dimadec": 2, "dimazin": 0, "dimtad": 0, "dimaunit": 0},
            **style,
        )
        if spec.get("angle_label_mm"):
            obj.set_location(Vec2(spec["angle_label_mm"]) / scale, leader=True)
        elif spec.get("angular_offset_mm"):
            obj.set_location(at + (at - o).normalize(spec["angular_offset_mm"] / scale), leader=False)
    else:
        # A reversed witness order can place both outside arrows inside the gap.
        p, q = sorted(points, key=lambda pt: pt[int(kind == "vertical")])
        if "depth_mm" in spec:
            style["override"] = {"dimtxsty": "SYMBOL"}
        if spec.get("circle_span"):
            # A gap could start the witness beyond the next concentric circle.
            style.setdefault("override", {})["dimexo"] = 0.0
        obj = m.add_linear_dim(base=at, p1=p, p2=q, angle=90 if kind == "vertical" else 0, **style)
        if text_at is not None:
            obj.set_location(Vec2(text_at) / scale, leader=bool(spec.get("feature")))
    obj.render()
    if "depth_mm" in spec or spec.get("equally_spaced"):
        # A zero-width MTEXT with spaces can wrap the depth into three rows.
        for label in obj.dimension.get_geometry_block().query("MTEXT"):
            label.dxf.width = len(label.plain_text()) * 2.8 / scale
    if halfway(value):
        # Change only the measured number in the print block, never the editable
        # <> field, quantity, pitch, separate depth or original definition points.
        for label in obj.dimension.get_geometry_block().query("MTEXT"):
            main, sep, depth = label.text.partition(" ↧ ")
            main = re.sub(r"\d+\.\d{2}(?!.*\d+\.\d{2})", display_value(value), main)
            label.text = main + sep + depth
    return obj.dimension


def verify_axis(doc, axis):
    line = doc.entitydb[axis["axis_handle"]]
    a, *opposite = (doc.entitydb[h] for h in axis["tangents"])
    j = axis["direction"]
    center = witness(line, "axis")
    circle = doc.entitydb[axis["circle"]]
    if (
        circle.dxftype() != "CIRCLE"
        or abs(
            (circle.dxf.center[axis["circle_direction"]] - axis["circle_origin_mm"]) * axis["coordinate_sign"]
            - axis["coordinate_mm"]
        )
        > TOL
        or abs(center[j] - axis["axis_origin_mm"] - axis["coordinate_mm"]) > TOL
    ):
        raise ValueError("孔轴与对应圆心的投影坐标不一致。")
    if (
        len(opposite) not in (1, 2)
        or any(
            edge.dxftype() != "LINE"
            or abs(edge.dxf.start[j] - edge.dxf.end[j]) > TOL
            or abs(abs(edge.dxf.start[j] - center[j]) - circle.dxf.radius) > TOL
            for edge in (a, *opposite)
        )
        or any(abs((a.dxf.start[j] + b.dxf.start[j]) / 2 - center[j]) > TOL for b in opposite)
    ):
        raise ValueError("孔轴未对正两侧投影轮廓。")
    spans = [sorted((edge.dxf.start[1 - j], edge.dxf.end[1 - j])) for edge in (a, *opposite)]
    lo, hi = spans[0]
    if (
        abs(lo - spans[1][0]) > TOL
        or abs(hi - spans[-1][1]) > TOL
        or (len(spans) == 3 and spans[1][1] >= spans[2][0])
        or abs(center[1 - j] - (lo + hi) / 2) > TOL
    ):
        raise ValueError("孔轴长度范围与投影轮廓不符。")


def verify_diameter(doc, record, kind):
    if kind not in ("horizontal", "vertical") or (
        record.get("cylinder_face") is None and not record.get("tooth_envelope")
    ):
        raise ValueError("真径尺寸缺少圆柱及轴向轮廓证据。")
    j = int(kind == "vertical")
    walls = [doc.entitydb[record["edge_" + k]] for k in ("a", "b")]
    spans = []
    for wall in walls:
        if (
            wall.dxftype() != "LINE"
            or wall.dxf.layer not in ("SECTION", "OUTLINE")
            or abs(wall.dxf.start[j] - wall.dxf.end[j]) > TOL
        ):
            raise ValueError("真径未标在同向轮廓上。")
        spans.append(sorted([wall.dxf.start[1 - j], wall.dxf.end[1 - j]]))
    if any(abs(u - v) > TOL for u, v in zip(*spans, strict=True)):
        raise ValueError("真径轮廓未对正。")
    if record.get("tooth_envelope"):
        proof = record["tooth_envelope"]
        if (
            len(set(proof["end_faces"])) != 2
            or abs(spans[0][1] - spans[0][0] - proof["width_mm"]) > TOL
            or abs(abs(walls[0].dxf.start[j] - walls[1].dxf.start[j]) - proof["tip_diameter_mm"]) > TOL
        ):
            raise ValueError("齿顶直径与两端实测齿圈不符。")
    if "depth_mm" in record and abs(spans[0][1] - spans[0][0] - record["depth_mm"]) > TOL:
        raise ValueError("孔深符号后的尺寸与两侧孔壁实际长度不一致。")


def verify_chamfers(doc, record, measured):
    edges = record["chamfer_edges"]
    if record["edge_a"] != edges[0] or len(set(edges)) != record.get("count", 1):
        raise ValueError("倒角数量或标注引用不符。")
    for h in edges:
        edge = doc.entitydb[h]
        leg = witness(edge, "end") - witness(edge, "start")
        if edge.dxftype() != "LINE" or max(abs(abs(x) - measured) for x in leg) > TOL:
            raise ValueError("C 倒角两边不等或未与实测值对应。")


def verify_pitch(doc, record, span):
    pitch = record["pitch"]
    step, n, j = pitch["step_mm"], pitch["intervals"], pitch["direction"]
    ends = (
        [a["circle"] for a in record["axes"]] if record.get("axes") else [record["edge_a"], record["edge_b"]]
    )
    if step <= 0 or n < 2 or abs(n * step - span) > TOL or abs(step - round(step, 2)) > TOL:
        raise ValueError("等距孔总距无法由图上间距和间隔数复算。")
    if [pitch["circles"][0][k] for k in (0, -1)] != ends:
        raise ValueError("等距孔的首末圆与标注端点不一致。")
    for row in pitch["circles"]:
        first = doc.entitydb[row[0]]
        if len(row) != n + 1:
            raise ValueError("等距孔数不符。")
        for k, h in enumerate(row):
            e = doc.entitydb[h]
            delta = e.dxf.center - first.dxf.center
            if (
                e.dxftype() != "CIRCLE"
                or abs(delta[j] - k * step) > TOL
                or abs(delta[1 - j]) > TOL
                or abs(e.dxf.radius - first.dxf.radius) > TOL
            ):
                raise ValueError("等距孔的孔心、共线或等径条件不成立。")


def same_boss_profile(a, b):
    """The side projection may coincide. The solid and the end circles must be independent."""
    axis = Vec3(a["axis"])
    return (
        a["end_view"] == b["end_view"] and a["end_circle"] != b["end_circle"]
        and set(a["cylinder_faces"]).isdisjoint(b["cylinder_faces"])
        and Vec2(a["center_mm"]).distance(b["center_mm"]) > TOL
        and abs(Vec2(a["center_mm"]).distance(b["center_mm"]) - Vec3(a["tip_3d"]).distance(b["tip_3d"])) <= TOL
        and axis.distance(b["axis"]) <= TOL
        and all(abs((Vec3(a[k]) - Vec3(b[k])).dot(axis)) <= TOL for k in ("base_3d", "tip_3d"))
        and all(abs(a[k] - b[k]) <= TOL and display_mm(a[k]) == display_mm(b[k])
                for k in ("diameter_mm", "height_mm"))
        and [[e["type"] for e in end] for end in a["end_faces"]]
        == [[e["type"] for e in end] for end in b["end_faces"]]
    )


def verify_bosses(doc, record, measured):
    """The shared side walls prove size, never quantity or end positions."""
    members = record["boss_witnesses"]
    if (
        not members or len(members) != record.get("count", 1)
        or [m["feature"] for m in members] != record["sources"]
        or len(set(record["sources"])) != len(members)
        or record["cylinder_face"] not in members[0]["cylinder_faces"]
    ):
        raise ValueError("凸台数量或来源与独立圆柱面不符。")
    wall = doc.entitydb[record["edge_a"]]
    for i, member in enumerate(members):
        dia, height = member["diameter_mm"], member["height_mm"]
        span = Vec3(member["tip_3d"]) - Vec3(member["base_3d"])
        if (
            any(not same_boss_profile(other, member) for other in members[:i])
            or len(member["end_faces"]) != 2 or not all(member["end_faces"])
            or abs(span.magnitude - height) > TOL
            or span.distance(Vec3(member["axis"]) * height) > TOL
            or not math.isclose(member["area_mm2"], math.pi * dia * height, rel_tol=1e-7)
            or abs(measured - (dia if record.get("true_diameter") else height)) > TOL
            or wall.dxftype() != "LINE" or abs(wall.dxf.start.distance(wall.dxf.end) - height) > TOL
        ):
            raise ValueError("凸台柱面、轴向或直段长度不符。")
        for key in ("end_circle", "location_circle"):
            circle = doc.entitydb.get(member[key])
            if (
                not circle or circle.dxftype() != "CIRCLE" or circle.dxf.layer != "OUTLINE"
                or Vec2(circle.dxf.center).distance(member["center_mm"]) > TOL
                or (key == "end_circle" and abs(2 * circle.dxf.radius - dia) > TOL)
            ):
                raise ValueError("凸台端圆或同心定位引用不符。")


def verify_copies(doc, record, measured):
    wall = record.get("other_wall")
    if wall and abs(support(doc, {**record, "edge_a": wall, "edge_b": wall})[1] - measured) > TOL:
        raise ValueError("凹腔两侧壁深度不符。")
    copies = record.get("copies", [])
    if copies and len({r["edge_b"] for r in [record, *copies]}) != record["count"]:
        raise ValueError("数量与独立的几何引用不符。")
    for other in (*copies, *record.get("aligned_slots", [])):
        if abs(support(doc, {**record, **other})[1] - measured) > TOL:
            raise ValueError("同组尺寸有差异，不能共用标注。")


def verify_bolt_circle(doc, record):
    proof = record["bolt_circle"]
    guide = doc.entitydb[proof["circle"]]
    datum = doc.entitydb[proof["datum"]]
    circles = [doc.entitydb[h] for h in proof["members"]]
    if (
        guide.dxftype() != "CIRCLE"
        or guide.dxf.layer != "CENTER"
        or datum.dxftype() != "CIRCLE"
        or datum.dxf.layer != "OUTLINE"
        or guide.dxf.center.distance(datum.dxf.center) > TOL
        or len(circles) < 3
        or len(set(proof["members"])) != len(circles)
    ):
        raise ValueError("孔组分布圆缺少同心基准或孔数不符。")
    center = Vec2(guide.dxf.center)
    angles = []
    for e in circles:
        if (
            e.dxftype() != "CIRCLE"
            or e.dxf.layer != "OUTLINE"
            or abs(e.dxf.radius - circles[0].dxf.radius) > TOL
            or abs(center.distance(e.dxf.center) - guide.dxf.radius) > TOL
        ):
            raise ValueError("孔组直径不同或孔心偏离分布圆。")
        angles.append((Vec2(e.dxf.center) - center).angle % math.tau)
    angles.sort()
    if any(
        abs(a - angles[0] - i * math.tau / len(angles)) * guide.dxf.radius > TOL for i, a in enumerate(angles)
    ):
        raise ValueError("孔组角距不等。")
    if record["kind"] == "diameter":
        if record["edge_a"] != proof["circle"]:
            raise ValueError("孔组直径引用错误。")
    else:
        a, b = (doc.entitydb[record["edge_" + k]] for k in ("a", "b"))
        if (
            any(e.dxf.layer != "CENTER" or center.distance(e.dxf.start) > TOL for e in (a, b))
            or Vec2(a.dxf.end).distance(center + Vec2(guide.dxf.radius, 0)) > TOL
            or b.dxf.end.distance(circles[proof["first"]].dxf.center) > TOL
        ):
            raise ValueError("孔组起始角与孔心或基准轴不符。")


def verify_circle_span(doc, record, kind, measured):
    """DIMLINEAR between opposite extrema of a single visible circle, never a pair of walls."""
    proof = record["circle_span"]
    handle = proof["circle"]
    ring = doc.entitydb[handle]
    axis = int(kind == "vertical")
    ends = ("south", "north") if axis else ("west", "east")
    if (
        kind not in ("horizontal", "vertical") or record.get("true_diameter")
        or not record.get("unsectioned") or handle != record["edge_a"] or handle != record["edge_b"]
        or ring.dxftype() != "CIRCLE" or ring.dxf.layer != "OUTLINE" or ring.dxf.invisible
        or (record["point_a"], record["point_b"]) != ends
        or record["feature"].split()[-1] != proof["role"] or proof["role"] not in ("孔径", "沉孔直径")
        or len(record["sources"]) != record["count"] or handle not in record["circle_handles"]
        or record["sources"][record["circle_handles"].index(handle)] != proof["source"]
        or abs(2 * ring.dxf.radius - measured) > TOL
    ):
        raise ValueError("整圆外置尺寸的原圈、对径、孔组或用途不符。")
    companion = proof.get("companion")
    if companion:
        other = doc.entitydb[companion]
        if (other.dxftype() != "CIRCLE" or other.dxf.layer != "OUTLINE"
                or ring.dxf.center.distance(other.dxf.center) > TOL
                or (other.dxf.radius - ring.dxf.radius) * (1 if proof["role"] == "孔径" else -1) <= TOL):
            raise ValueError("同心孔与沉孔的引用不符。")
    dim = doc.entitydb[record["dimension_handle"]]
    a, b = Vec2(dim.dxf.defpoint2), Vec2(dim.dxf.defpoint3)
    if (a.lerp(b).distance(Vec2(ring.dxf.center)) > TOL or abs(a.distance(b) - measured) > TOL
            or dim.dxf.text != decoration(record)[0].replace("Ø", "%%c") + "<>" + decoration(record)[1]):
        raise ValueError("整圆尺寸不是过心实测直径。")
    graphics = list(dim.virtual_entities())
    tips = [e.dxf for e in graphics if e.dxftype() == "INSERT"]
    lines = [e.dxf for e in graphics if e.dxftype() == "LINE"]
    factor = doc.dimstyles.get(dim.dxf.dimstyle).dxf.dimscale
    pos = dim.dxf.defpoint[1 - axis]
    if len(tips) != 2 or abs(pos - ring.dxf.center[1 - axis]) <= ring.dxf.radius:
        raise ValueError("整圆尺寸线必须外置并保留两个箭头。")
    for pt in (a, b):
        end = Vec2(pos, pt.y) if axis else Vec2(pt.x, pos)
        if not any(
            Vec2(t.insert).distance(end) < TOL and t.name.upper() == "_CLOSEDFILLED"
            and abs(t.xscale - 4 * factor) < TOL and abs(t.yscale - 4 * factor) < TOL for t in tips
        ) or not any(
            Vec2(line.start).distance(pt) < TOL and abs(line.end[axis] - pt[axis]) < TOL
            and (line.end[1 - axis] - pos) * (pos - pt[1 - axis]) > 0 for line in lines
        ):
            raise ValueError("整圆尺寸的实心箭头或尺寸界线未对应原圈极点。")


def verify_features(doc, record, kind, measured):
    verify_copies(doc, record, measured)
    if "boss_witnesses" in record:
        verify_bosses(doc, record, measured)
    if record.get("circle_span"):
        verify_circle_span(doc, record, kind, measured)
    if rings := record.get("circle_handles"):
        if record["edge_a"] not in rings or len(set(rings)) != record["count"]:
            raise ValueError("孔径数量或圆引用不符。")
        for handle in rings:
            edge = doc.entitydb[handle]
            if edge.dxftype() != "CIRCLE" or abs(2 * edge.dxf.radius - measured) > TOL:
                raise ValueError("同组投影孔径不一致。")
    if record.get("solid_extremes") and display_mm(record["solid_extremes"]["span_mm"]) != display_mm(
        measured
    ):
        raise ValueError("实体外形尺寸与回读投影不一致。")
    if record.get("bolt_circle"):
        verify_bolt_circle(doc, record)
    if record.get("true_diameter"):
        verify_diameter(doc, record, kind)
        if record.get("rim_circle"):
            rim, bore = (doc.entitydb[record[k]] for k in ("rim_circle", "bore_circle"))
            if (rim.dxftype() != "CIRCLE" or bore.dxftype() != "CIRCLE"
                    or abs(2 * rim.dxf.radius - measured) > TOL
                    or rim.dxf.center.distance(bore.dxf.center) > TOL):
                raise ValueError("外径与端视整圆或同轴孔不一致。")
    if record.get("chamfer_edges"):
        verify_chamfers(doc, record, measured)
    if record.get("pitch"):
        verify_pitch(doc, record, measured)
    for h in record.get("arc_handles", []):
        arc = doc.entitydb[h]
        if arc.dxftype() != "ARC" or abs(arc.dxf.radius - measured) > TOL:
            raise ValueError("同组圆角半径不一致。")
    if record.get("slot_ends"):
        for h in record["slot_ends"]:
            arc = doc.entitydb[h]
            if (
                not slot_semicircle(arc)
                or abs(arc.dxf.radius * (1 if kind == "radius" else 2) - measured) > TOL
            ):
                raise ValueError("槽宽与两个端部半圆的投影不符。")
    for axis in record.get("axes", []):
        verify_axis(doc, axis)


def verify(doc, record):
    """Re-resolve source handles in the reopened drawing, including both coordinates."""
    kind = record["kind"]
    unit = "deg" if kind == "angular" else "mm"
    eid = record["dimension_handle"]
    e = doc.entitydb[eid]
    points, value = support(doc, record)
    measured = float(e.get_measurement())
    if (
        e.dxftype() != "DIMENSION"
        or e.dimtype != {"horizontal": 0, "vertical": 0, "angular": 5, "diameter": 3, "radius": 4}[kind]
        or "<>" not in e.dxf.text
        or abs(value - measured) > TOL
        or abs(record.get("expected_" + unit, value) - value) > TOL
    ):
        raise ValueError(f"尺寸 {eid} 类型、实测值或引用不符。")
    if kind in ("horizontal", "vertical"):
        if abs(e.dxf.angle - (90 if kind == "vertical" else 0)) > TOL:
            raise ValueError("尺寸方向不符。")
        points = sorted(points, key=lambda pt: pt[int(kind == "vertical")])
        actual = [Vec2(e.dxf.defpoint2), Vec2(e.dxf.defpoint3)]
    elif kind == "angular":
        actual = [Vec2(e.dxf.get(k)) for k in ("defpoint4", "defpoint2", "defpoint3")]
    else:
        p, q = Vec2(e.dxf.defpoint), Vec2(e.dxf.defpoint4)
        actual = [p.lerp(q) if kind == "diameter" else p]
        if not on_arc(doc.entitydb[record["edge_a"]], (q - actual[0]).angle_deg):
            raise ValueError("回读引线未对应所选弧段。")
        if record.get("center_side"):
            graphics = list(e.virtual_entities())
            arrows = [v.dxf for v in graphics if v.dxftype() == "INSERT"]
            scale = doc.dimstyles.get(e.dxf.dimstyle).dxf.dimscale
            ray = (q - p).normalize()
            elbow = Vec2(record["paper_at_mm"]) * scale
            if (len(arrows) != 1 or Vec2(arrows[0].insert).distance(q) > TOL
                    or abs(arrows[0].xscale - 4 * scale) > TOL
                    or Vec2.from_deg_angle(arrows[0].rotation).distance(ray) > TOL
                    or p.distance(elbow) < TOL or (p - elbow).normalize().distance(ray) > TOL
                    or not any(Vec2(v.dxf.start).distance(q - ray * (4 * scale)) < TOL
                               and Vec2(v.dxf.end).distance(elbow) < TOL
                               for v in graphics if v.dxftype() == "LINE")):
                raise ValueError("圆心侧引线的箭头或连接线与实测圆弧不符。")
    if any(p.distance(q) > TOL for p, q in zip(points, actual, strict=True)):
        raise ValueError(f"尺寸 {eid} 定义点与投影几何不符。")
    shown = [v.plain_text() for v in e.virtual_entities() if v.dxftype() in {"TEXT", "MTEXT"}]
    prefix, suffix = decoration(record)
    prefix += {"diameter": "Ø", "radius": "R"}.get(kind, "")
    verify_features(doc, record, kind, measured)
    if kind == "angular":
        suffix = "°"
    display = display_value(measured)
    if halfway(measured) or halfway(record.get("depth_mm", 0)):
        record["rounding_tie"] = True
    if shown != [prefix + display + suffix]:
        raise ValueError(f"尺寸 {eid} 显示或精度不符 {shown}。")
    record.update(
        {
            "witness_model_mm": [list(p) for p in points],
            "expected_" + unit: value,
            "measured_" + unit: measured,
            "displayed": shown,
            "points_verified": True,
        }
    )
