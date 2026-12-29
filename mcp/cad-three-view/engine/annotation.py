"""Editable DXF dimensions with explicit geometry witnesses and post-save checks."""

from __future__ import annotations

import math

from ezdxf.math import Vec2

TOL = 1e-6
EXTREMA = {"east": 0, "north": 90, "west": 180, "south": 270}


def on_arc(edge, deg):
    if edge.dxftype() == "CIRCLE":
        return True
    start = edge.dxf.start_angle
    span = (edge.dxf.end_angle - start) % 360
    return (deg - start) % 360 <= span + 1e-7 or (start - deg) % 360 < 1e-7


def witness(edge, which, pair=None):
    kind = edge.dxftype()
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
                p = origin * 2 - end if extend else end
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


def create(doc, spec, scale):
    points, value = support(doc, spec)
    m = doc.modelspace()
    kind = spec["kind"]
    at = Vec2(spec["paper_at_mm"]) / scale
    text_at = spec.get("text_at_mm")
    count = spec.get("count", 1)
    # Keep the native <> measurement placeholder, including on grouped through holes.
    prefix = f"{count}×" if count > 1 else ""
    style = {
        "dimstyle": "GBT",
        "dxfattribs": {"layer": "DIM"},
        "text": prefix + ("%%c" if spec.get("true_diameter") else "") + "<>",
    }
    if kind in ("diameter", "radius", "angular") and text_at is not None:
        raise ValueError("仅线性尺寸可独立指定文字位置。")
    if kind in ("diameter", "radius"):
        edge = doc.entitydb[spec["edge_a"]]
        center = points[0]
        if at.distance(center) < TOL or not on_arc(edge, (at - center).angle_deg):
            raise ValueError("径向引线未落在所选圆弧上。")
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
    else:
        p, q = points
        obj = m.add_linear_dim(base=at, p1=p, p2=q, angle=90 if kind == "vertical" else 0, **style)
        if text_at is not None:
            obj.set_location(Vec2(text_at) / scale, leader=bool(spec.get("feature")) and value * scale >= 9)
    obj.render()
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
    if kind not in ("horizontal", "vertical") or record.get("cylinder_face") is None:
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
        actual = [Vec2(e.dxf.defpoint2), Vec2(e.dxf.defpoint3)]
    elif kind == "angular":
        actual = [Vec2(e.dxf.get(k)) for k in ("defpoint4", "defpoint2", "defpoint3")]
    else:
        p, q = Vec2(e.dxf.defpoint), Vec2(e.dxf.defpoint4)
        actual = [p.lerp(q) if kind == "diameter" else p]
        if not on_arc(doc.entitydb[record["edge_a"]], (q - actual[0]).angle_deg):
            raise ValueError("回读引线未对应所选弧段。")
    if any(p.distance(q) > TOL for p, q in zip(points, actual, strict=True)):
        raise ValueError(f"尺寸 {eid} 定义点与投影几何不符。")
    shown = [v.plain_text() for v in e.virtual_entities() if v.dxftype() in {"TEXT", "MTEXT"}]
    prefix = {"diameter": "Ø", "radius": "R"}.get(kind, "")
    if record.get("true_diameter"):
        prefix = "Ø"
        verify_diameter(doc, record, kind)
    for axis in record.get("axes", []):
        verify_axis(doc, axis)
    if record.get("count", 1) > 1:
        prefix = f"{record['count']}×{prefix}"
    suffix = "°" if kind == "angular" else ""
    variants = {f"{prefix}{measured:.2f}{suffix}"}
    low = math.floor(measured * 100)
    if unit == "mm" and abs(measured - (low + 0.5) / 100) < 1e-9:
        variants = {f"{prefix}{n / 100:.2f}{suffix}" for n in (low, low + 1)}
        record["rounding_tie"] = True
    if len(shown) != 1 or shown[0] not in variants:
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
