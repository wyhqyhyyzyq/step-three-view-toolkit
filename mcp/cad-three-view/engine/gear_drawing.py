"""GB/T 4459.2-2003 §3. Three first-angle views and a real, tooth-free axial hatch."""

import math
from collections import defaultdict

from annotation import TOL, on_arc, witness
from cut_regions import plane_regions
from ezdxf.enums import TextEntityAlignment
from ezdxf.math import Vec2, Vec3
from machining import diameter, lines, mark_orbit
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from project_step import projected_curves
from section_choice import Cut, pair_in_section
from section_visibility import uncovered
from sections import draw, fits_section, prepare_cut
from shapely import box, unary_union


def projections(gear, dirs):
    # Remove coincident back edges, not any part of the bore, key or hub.
    result = {}
    for direction in dirs.values():
        curves = projected_curves(gear.tip_body, *direction)
        seen = set()
        for group in ("visible", "hidden"):
            keep = []
            for c in curves[group]:
                if c["type"] == "circle":
                    key = ("circle", *(round(x, 6) for x in (*c["center"], c["radius"])))
                elif c["type"] == "line":
                    key = ("line", *sorted(tuple(round(x, 6) for x in p) for p in c["points"]))
                elif c["type"] == "arc":
                    key = (
                        "arc",
                        *(round(x, 6) for x in (*c["center"], c["radius"], c["start_angle"], c["end_angle"])),
                    )
                else:
                    keep.append(c)
                    continue
                if key not in seen:
                    keep.append(c)
                    seen.add(key)
            curves[group] = keep
        result[direction] = curves
    return result


def parameter_strip(doc, data, scale):
    model = doc.modelspace()
    title = next(t for t in model.query("TEXT") if t.dxf.text == "机械零件三视图")
    params = data["design"]
    title.dxf.text = (
        ("" if params else "疑似")
        + "直齿圆柱齿轮"
        + ("（内齿）" if data["kind"] == "internal" else "（外齿）")
    )
    values = [f"z = {data['teeth']}"]
    if data["pitch_diameter_mm"] is not None:
        values.append(f"m = {data['pitch_diameter_mm'] / data['teeth']:.2f}")
    if "pressure_angle_deg" in params:
        values.append(f"α = {params['pressure_angle_deg']:.2f}°")
    if "profile_shift" in params:
        values.append(f"x = {params['profile_shift']:.2f}")
    model.add_text(
        "        ".join(values),
        dxfattribs={
            "layer": "TEXT",
            "style": "NUM",
            "height": 3.5 / scale,
        },
    ).set_placement((212 / scale, 277 / scale), align=TextEntityAlignment.MIDDLE_CENTER)
    if data["pitch_diameter_mm"] is None:
        model.add_text(
            "分度圆待核",
            dxfattribs={
                "layer": "TEXT",
                "style": "CN",
                "height": 3.5 / scale,
            },
        ).set_placement((332 / scale, 277 / scale), align=TextEntityAlignment.MIDDLE_CENTER)


def section(select, shape, gear, u, normal):
    # Cut the original as well. The representation core must equal the
    # material actually intersected by the plane outside the tooth band.
    top, front = select.views["top"], select.views["front"]
    x, origin = gear.axis, gear.origin
    size = (front.hi - front.lo).magnitude * 4
    raw = plane_regions(shape, origin, x, u, size, strict=True)
    loops = plane_regions(gear.core, origin, x, u, size, strict=True)
    area = unary_union([r.polygon for r in raw])
    core = unary_union([r.polygon for r in loops])
    w, rf = gear.data["width_mm"], gear.data["root_diameter_mm"] / 2
    inside, outside = sorted([rf, gear.data["tip_diameter_mm"] / 2])
    bands = unary_union([box(0, s * inside, w, s * outside) for s in (-1, 1)])
    error = area.difference(bands).symmetric_difference(core).area
    if error > max(TOL, core.area * 1e-6):
        raise ValueError("齿根内的断面与原模型切面不符。")
    caption_y = 129
    # Retain the verified root body: its bores, keyway and hub are unchanged.
    # The tooth band is drawn separately, never hatched or projected as flanks.
    cut = Cut(top, origin, x, u, loops)
    prepare_cut(gear.core, cut, size)
    sec = draw(select.doc, cut, top.scale, "A", 87, caption_y, 4.5)
    if sec is None or Vec3(sec.evidence["normal_toward_viewer"]).distance(normal) > TOL:
        raise ValueError("齿轮轴向剖面超出可用图幅或剖切方向不符。")
    # The unhatched teeth can extend beyond the cut through the core.
    tip = gear.data["tip_diameter_mm"] / 2
    sec.lo = Vec2(sec.lo.x, min(sec.lo.y, sec.origin.y - tip))
    sec.hi = Vec2(sec.hi.x, max(sec.hi.y, sec.origin.y + tip))
    if not fits_section(sec.lo, sec.hi, top.scale, caption_y):
        raise ValueError("齿轮轴向剖面超出可用图幅，齿顶超出剖面范围。")
    sec.bounds = [s * top.scale for s in (*sec.lo, *sec.hi)]
    sec.evidence.update(
        bores=[],
        slots=[],
        original_cut_mm2=area.area,
        excluded_teeth_mm2=area.intersection(bands).area,
        material_difference_mm2=error,
    )
    select.views[sec.name] = sec
    return sec


def mark_key(select, view, center):
    # Straight internal keyway. Require two walls meeting the same bore
    # and a bottom normal to its median plane. Avoid fitting a circle to a spline.
    edges = [e for e in view.edges if e.dxftype() == "LINE"]
    for floor in edges:
        a, b = (witness(floor, k) for k in ("start", "end"))
        j = int(abs(a.y - b.y) > abs(a.x - b.x))
        if abs(a[1 - j] - b[1 - j]) > TOL or abs(a.lerp(b)[j] - center[j]) > TOL:
            continue
        direction = 1 if a[1 - j] > center[1 - j] else -1
        corners = []
        for pt in (a, b):
            for wall in edges:
                p, q = witness(wall, "start"), witness(wall, "end")
                if q.distance(pt) < TOL:
                    p, q = q, p
                if (
                    p.distance(pt) < TOL
                    and abs(q[j] - pt[j]) < TOL
                    and direction * (pt[1 - j] - q[1 - j]) > TOL
                ):
                    corners.append(q)
        if len(corners) != 2:
            continue
        pole = ("south" if direction > 0 else "north") if not j else ("west" if direction > 0 else "east")
        arcs = [
            e
            for e in view.arcs
            if Vec2(e.dxf.center).distance(center) < TOL
            and all(abs(p.distance(center) - e.dxf.radius) < TOL for p in corners)
        ]
        far = next(
            (e for e in arcs if on_arc(e, {"south": 270, "north": 90, "west": 180, "east": 0}[pole])), None
        )
        if not far:
            continue
        h = floor.dxf.handle
        select.linear(view, "键槽宽", j, (h, "start"), (h, "end"), direction, sources=["keyway"])
        select.linear(
            view,
            "键槽孔底距",
            1 - j,
            (h, "start"),
            (far.dxf.handle, pole),
            1 if a[j] > center[j] else -1,
            sources=["keyway"],
        )
        return True
    return False


def mark_mounts(select, gear, left, sec, tip_circle, normal, up, line):
    """A bolt circle needs actual holes. The gear reference circle is unrelated."""
    groups = defaultdict(list)
    for band in gear.bores:
        offset = band.start - gear.origin
        radius = offset.cross(gear.axis).magnitude
        groups[round(radius, 6), round(band.diameter, 6)].append(band)
    marked = set()
    for group in groups.values():
        circles = [left.circle(left.point(b.start), b.diameter) for b in group]
        if not all(circles) or len({c.dxf.handle for c in circles}) != len(group):
            continue
        width = gear.data["width_mm"]
        hits = []
        for band in group:
            offset = band.start - gear.origin
            if abs(offset.dot(normal)) > TOL:
                continue
            y = offset.dot(up)
            pair = pair_in_section(sec.edges, 1, y, band.diameter, (0, width))
            if pair:
                hits.append((y, band, pair))
        if not hits:
            continue
        y, band, pair = max(hits, key=lambda t: t[0])
        ids = [f"cylinder/{b.faces[0]}" for b in group]
        if not mark_orbit(select, left, circles, tip_circle, ids):
            continue
        diameter(
            select,
            sec,
            pair,
            band.diameter,
            "安装孔直径",
            1,
            ids,
            cylinder_face=band.faces[0],
            count=len(group),
            equally_spaced=True,
        )
        for station, _, _ in hits:
            pad = 2 / sec.scale
            line("CENTER", sec.origin + Vec2(-pad, station), sec.origin + Vec2(width + pad, station))
        marked.update(i for b in group for i in b.faces)
    return marked


def annotate(select, shape, faces, gear):
    doc, data = select.doc, gear.data
    front, top, left = (select.views[n] for n in ("front", "top", "left"))
    scale = front.scale
    model = doc.modelspace()
    parameter_strip(doc, data, scale)
    normal = Vec3(front.geo["normal_toward_viewer"])
    sec = section(select, shape, gear, Vec3(front.geo["screen_up"]), normal)
    internal = data["kind"] == "internal"
    width = data["width_mm"]
    tip, root = (data[k + "_diameter_mm"] / 2 for k in ("tip", "root"))
    pitch = data["pitch_diameter_mm"]
    if pitch is None:
        select.gaps.append("待确认齿轮类别和分度圆，未从齿顶、齿根反推模数。请提供设计模数或分度圆直径。")
    if data["land_radial_variation_mm"] > TOL:
        select.gaps.append("端面齿顶或齿根圆弧微偏心，采用绕轴径向极值，需核实设计直径。")
    if "pressure_angle_deg" not in data["design"]:
        select.gaps.append("压力角未提供，齿形与加工要求需核设计图。")
    doc.linetypes.new("GBT_PITCH", dxfattribs={"pattern": [7.625, 6.0, -0.75, 0.125, -0.75]})
    doc.layers.new("GEAR_PITCH", dxfattribs={"lineweight": 25, "linetype": "GBT_PITCH"})
    doc.layers.new("GEAR_ROOT", dxfattribs={"lineweight": 25})
    evidence = data["marks"] = []

    def line(layer, a, b):
        factor = 1 / scale
        if layer in ("CENTER", "GEAR_PITCH"):
            # Two equal halves around one long dash. A gap at the centre
            # would obscure the actual crossing in the end view.
            period, dash = (15, 10) if layer == "CENTER" else (7.625, 6)
            length = a.distance(b)
            half_cycles = max(1, round((length * scale - dash) / (2 * period)))
            factor = length / (2 * half_cycles * period + dash)
        e = model.add_line(a, b, dxfattribs={"layer": layer, "ltscale": factor})
        evidence.append(
            {"layer": layer, "handle": e.dxf.handle, "start": list(a), "end": list(b), "ltscale": factor}
        )
        return e.dxf.handle

    pt = left.point(gear.origin)
    tip_circle = left.circle(pt, 2 * tip)
    if tip_circle is None:
        raise ValueError("端视图未找到完整齿顶圆，需核对轴向遮挡。")
    data["tip_circle"] = tip_circle.dxf.handle
    data["end_view_center"] = list(pt)
    for layer, radius in (("GEAR_ROOT", root), ("GEAR_PITCH", pitch / 2 if pitch else None)):
        if radius is not None:
            circumference = math.tau * radius
            factor = circumference / (7.625 * max(4, round(circumference * scale / 7.625)))
            e = model.add_circle(pt, radius, dxfattribs={"layer": layer, "ltscale": factor})
            evidence.append(
                {
                    "layer": layer,
                    "handle": e.dxf.handle,
                    "center": list(pt),
                    "radius": radius,
                    "ltscale": factor,
                }
            )
    for v in (Vec2(1, 0), Vec2(0, 1)):
        span = v * ((left.hi - left.lo).x / 2 + 3 / scale)
        line("CENTER", pt - span, pt + span)
    for view in (front, top, sec):
        center = sec.origin if view is sec else view.point(gear.origin)
        line("CENTER", Vec2(view.lo.x - 3 / scale, center.y), Vec2(view.hi.x + 3 / scale, center.y))
        for sign in (-1, 1):
            if pitch:
                offset = center + Vec2(0, sign * pitch / 2)
                line("GEAR_PITCH", offset - Vec2(2.5 / scale, 0), offset + Vec2(width + 2.5 / scale, 0))
            if view is not sec and not internal:
                offset = center + Vec2(0, sign * root)
                line("GEAR_ROOT", offset, offset + Vec2(width, 0))
    body_edges = lines(front, front.point(gear.origin))
    tooth_edges = []
    roots = pair_in_section(sec.edges, 1, 0, 2 * root, (0, width))
    if not roots:
        raise ValueError("轴向剖面未形成两条完整的齿根线。")
    data["root_lines"] = [edge[0] for edge in roots]
    # On an internal gear a projected end rim can already span the tooth ends.
    rims = [
        (Vec2(edge.dxf.start), Vec2(edge.dxf.end))
        for h in sec.evidence["rear_visible"]
        if (edge := doc.entitydb[h]).dxftype() == "LINE"
    ]
    for sign in (-1, 1):
        a, b = Vec2(0, sign * tip), Vec2(width, sign * tip)
        for x in (0, width):
            for p, q in uncovered(sec.origin + Vec2(x, sign * root), sec.origin + Vec2(x, sign * tip), rims):
                line("SECTION", p, q)
        h = line("SECTION", sec.origin + a, sec.origin + b)
        tooth_edges.append((h, a, b))
    sec.evidence["outline"].extend(m["handle"] for m in evidence if m["layer"] == "SECTION")
    tips = tooth_edges if internal else pair_in_section(body_edges, 1, 0, 2 * tip, (0, width))
    # Put a projecting hub's diameter on its own side, with the outside
    # diameter opposite. Neither witness should cross the gear blank.
    start = front.point(gear.origin).x
    tip_side = 1 if not internal and front.lo.x < start - TOL else -1
    diameter(
        select,
        sec if internal else front,
        tips,
        2 * tip,
        "齿顶圆直径",
        tip_side,
        [f"rim/{i}" for i in data["end_faces"]],
        tooth_envelope={k: data[k] for k in ("tip_diameter_mm", "width_mm", "end_faces")},
    )
    if abs(front.hi.x - front.lo.x - width) > TOL:
        select.overall(top, 0, 1, "端面总长")
    h = tooth_edges[0][0]
    select.linear(
        sec,
        "齿宽",
        0,
        (h, "start"),
        (h, "end"),
        -1,
        expected=width,
        sources=[f"rim/{i}" for i in data["end_faces"]],
    )
    mounts = mark_mounts(select, gear, left, sec, tip_circle, normal, Vec3(front.geo["screen_up"]), line)
    seen, other_faces = set(), []
    stations = [0, width, front.lo.x - start, front.hi.x - start]
    for i, _, surf, _ in faces:
        if i in mounts or i in data["tooth_faces"]:
            continue
        if surf.GetType() != GeomAbs_Cylinder:
            if surf.GetType() != GeomAbs_Plane:
                other_faces.append(i)
            continue
        cyl = surf.Cylinder()
        direction = Vec3(cyl.Axis().Direction().Coord())
        base = Vec3(cyl.Location().Coord()) - gear.origin
        if direction.cross(gear.axis).magnitude > TOL or base.cross(gear.axis).magnitude > TOL:
            select.gaps.append(f"圆柱面 {i} 非同轴，需补核位置和直径。")
            continue
        dia = 2 * cyl.Radius()
        ends = sorted(
            (base + direction * t).dot(gear.axis) for t in (surf.FirstVParameter(), surf.LastVParameter())
        )
        key = tuple(round(v, 6) for v in (dia, *ends))
        if key in seen:
            continue
        seen.add(key)
        if any(min(abs(end - s) for s in stations) > TOL for end in ends):
            select.gaps.append(f"圆柱面 {i} 的轴向台阶位置需复核。")
        visible = pair_in_section(body_edges, 1, 0, dia, ends)
        pair = visible or pair_in_section(sec.edges, 1, 0, dia, ends)
        diameter(
            select,
            front if visible else sec,
            pair,
            dia,
            ("外圆" if visible else "剖面直径") + f" {i}",
            -1 if ends[1] <= TOL else 1,
            [f"cylinder/{i}"],
            cylinder_face=i,
        )
    if other_faces:
        select.gaps.append(f"齿圈外的曲面 {other_faces} 需核实轮廓与标注。")
    if stations[2] < -TOL and stations[3] > width + TOL:
        select.gaps.append("双侧轮毂需另核齿圈轴向定位。")
    if left.arcs and not mark_key(select, left, pt):
        select.gaps.append("端面非整圆结构需另核定位与轮廓。")
    return [sec.evidence]


def verify_gear(doc, data):
    """Re-read the convention lines separately from editable dimension checks."""

    def by_layer(entity):
        return entity.dxf.lineweight == -1 and entity.dxf.linetype.upper() == "BYLAYER"

    circle = doc.entitydb[data["tip_circle"]]
    if (
        circle.dxftype() != "CIRCLE"
        or circle.dxf.layer != "OUTLINE"
        or not by_layer(circle)
        or Vec2(circle.dxf.center).distance(data["end_view_center"]) > TOL
        or abs(2 * circle.dxf.radius - data["tip_diameter_mm"]) > TOL
    ):
        raise ValueError("齿顶圆回读失败。")
    if doc.linetypes.get("GBT_PITCH").simplified_line_pattern() != (6.0, 0.75, 0.125, 0.75):
        raise ValueError("分度圆点画线节距不符。")
    for name, weight, style in (
        ("OUTLINE", 50, "Continuous"),
        ("SECTION", 50, "Continuous"),
        ("CENTER", 18, "GBT_CENTER"),
        ("GEAR_ROOT", 25, "Continuous"),
        ("GEAR_PITCH", 25, "GBT_PITCH"),
    ):
        layer = doc.layers.get(name)
        if layer.dxf.lineweight != weight or layer.dxf.linetype.upper() != style.upper():
            raise ValueError(f"齿轮图层 {name} 线型或线宽不符。")
    a, b = (doc.entitydb[h] for h in data["root_lines"])
    if (
        any(
            e.dxf.layer != "SECTION"
            or e.dxftype() != "LINE"
            or not by_layer(e)
            or abs(e.dxf.start.y - e.dxf.end.y) > TOL
            or abs(abs(e.dxf.start.x - e.dxf.end.x) - data["width_mm"]) > TOL
            for e in (a, b)
        )
        or abs(abs(a.dxf.start.y - b.dxf.start.y) - data["root_diameter_mm"]) > TOL
    ):
        raise ValueError("剖面齿根实线回读失败。")
    for layer, field, line_count in (
        ("GEAR_PITCH", "pitch_diameter_mm", 6),
        ("GEAR_ROOT", "root_diameter_mm", 0 if data["kind"] == "internal" else 4),
    ):
        diameter_mm = data[field]
        rings = doc.modelspace().query(f'CIRCLE[layer=="{layer}"]')
        lines = doc.modelspace().query(f'LINE[layer=="{layer}"]')
        if (
            len(rings) != int(diameter_mm is not None)
            or len(lines) != (line_count if diameter_mm is not None else 0)
            or any(abs(2 * ring.dxf.radius - diameter_mm) > TOL for ring in rings)
        ):
            raise ValueError(f"{layer} 表示线数量或直径不符。")
    for item in data["marks"]:
        e = doc.entitydb[item["handle"]]
        if "center" in item:
            valid = (
                e.dxftype() == "CIRCLE"
                and abs(e.dxf.radius - item["radius"]) < TOL
                and Vec2(e.dxf.center).distance(circle.dxf.center) < TOL
            )
        else:
            valid = e.dxftype() == "LINE" and all(
                Vec2(e.dxf.get(k)).distance(item[k]) < TOL for k in ("start", "end")
            )
        if (
            not valid
            or not by_layer(e)
            or e.dxf.layer != item["layer"]
            or abs(e.dxf.ltscale - item["ltscale"]) > TOL
        ):
            raise ValueError("齿轮表示线回读不符。")
    data["verified"] = True
