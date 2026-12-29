"""Collapse only geometrically proven constraints, never dimensions with merely identical text."""

from itertools import pairwise
from math import isclose, pi

from annotation import TOL, support, verify_axis, verify_pitch, witness
from ezdxf.math import Vec2


def group_stations(items, coordinate):
    """Use the actual first axis in a row, not rounded coordinates that can split a rotated row."""
    groups = {}
    for item in items:
        at = coordinate(item)
        station = next((k for k in groups if abs(k - at) <= TOL), at)
        groups.setdefault(station, []).append(item)
    return groups


def stations_with_pitch(stations, j, family):
    """A centered slot or extra end holes must not split a row of equal-pitch holes."""
    cols, slots = [], []
    for _, rows in sorted(stations.items()):
        col = {(round(p[1 - j], 6), family[fid]): (p, key, fid) for p, key, fid in rows if fid in family}
        if col:
            cols.append(col)
        aligned = [r for r in rows if r[2] not in family]
        if aligned:
            slots.append(aligned)
    if cols:
        yield list(cols[0].values()), None
    start = 0
    while start + 1 < len(cols):

        def pos(k):
            return next(iter(cols[k].values()))[0][j]

        step = round(pos(start + 1) - pos(start), 2)
        end = start
        common = set(cols[start])
        for k in range(start + 1, len(cols)):
            if not common.intersection(cols[k]) or abs(pos(k) - pos(start) - (k - start) * step) > TOL:
                break
            # Each intermediate column must be explained by the same row(s).
            if k > start + 1 and not cols[k - 1].keys() <= common.intersection(cols[k]):
                break
            common.intersection_update(cols[k])
            end = k
        pitch = None
        if step > 0 and end - start >= 2:
            run = cols[start : end + 1]
            pitch = {
                "direction": j,
                "step_mm": step,
                "intervals": end - start,
                "circles": [[col[key][1][0] for col in run] for key in sorted(common)],
                "sources": [r[2] for col in run for r in col.values()],
            }
        start = max(start + 1, end)
        yield list(cols[start].values()), pitch
    for slot in slots:
        yield slot, None


def symmetric_plate(select, volume):
    """Check a simple plate's net volume independently before using a plane of symmetry."""
    face, top = select.views["front"], select.views["top"]
    pts = select.located.get("front", [])
    if not pts or select.gaps or len(select.located) != 1:
        return None
    slots = [pt for pt, key, _ in pts if key[1] == "slot_center"]
    if len(slots) > 1 or len(pts) != sum(map(len, select.hole_groups)) + len(slots):
        return None
    size = face.hi - face.lo
    area = size.x * size.y
    for d in select.items:
        if d.get("chamfer_edges"):
            leg = d["expected_mm"]
            actual = [
                witness(select.doc.entitydb[h], "start").lerp(witness(select.doc.entitydb[h], "end"))
                for h in d["chamfer_edges"]
            ]
            corners = [
                Vec2(x, y)
                for x in (face.lo.x + leg / 2, face.hi.x - leg / 2)
                for y in (face.lo.y + leg / 2, face.hi.y - leg / 2)
            ]
            if len(actual) != 4 or any(min(pt.distance(q) for q in actual) > TOL for pt in corners):
                return None
            area -= 2 * d["expected_mm"] ** 2
    if slots:
        length, width = (
            next(i["expected_mm"] for i in select.items if i["feature"].endswith(k))
            for k in (" 槽长", " 槽宽")
        )
        area -= (length - width) * width + pi * (width / 2) ** 2
    net = area * (top.hi.y - top.lo.y)
    for group in select.hole_groups:
        for row, _, _, circle in group:
            p = row["parameters"]
            if p["bottom"] not in ("through", "flat"):
                return None
            net -= pi * circle.dxf.radius**2 * p["depth"]
            cb = p.get("cbore")
            if cb:
                net -= pi * (cb["diameter"] / 2) ** 2 * cb["depth"]
    return (face, slots) if isclose(net, volume, rel_tol=1e-9, abs_tol=TOL) else None


def mirrored(group, j, mid):
    return all(
        any(
            abs(pt[j] + other[j] - 2 * mid) <= TOL and abs(pt[1 - j] - other[1 - j]) <= TOL
            for _, _, other, _ in group
        )
        for _, _, pt, _ in group
    )


def centered_span(doc, spans, j, origin, end):
    for span in spans:
        pts, value = support(doc, span.get("_original", span))
        if (
            abs(value - round(value, 2)) <= TOL
            and abs(pts[0][j] - origin) <= TOL
            and abs(pts[1][j] - end) <= TOL
        ):
            return span["feature"]
    return None


def symmetry_plan(select, volume):
    # A measured concentric rim proves the two radial offsets directly, even
    # when a non-axisymmetric hub prevents treating the whole part as turned.
    rim = next((i for i in select.items if i.get("rim_circle")), None)
    plate = (select.views["front"], []) if rim else symmetric_plate(select, volume)
    if not plate:
        return {}
    face, slots = plate
    center, size = face.lo.lerp(face.hi), face.hi - face.lo
    plan = {}
    for j, name in enumerate("XY"):
        if any(abs(pt[j] - center[j]) > TOL for pt in slots):
            continue
        if not all(mirrored(group, j, center[j]) for group in select.hole_groups):
            continue
        offsets = [d for d in select.items if d["feature"].endswith(" 定位" + name)]
        spans = [d for d in select.items if d["feature"].endswith(" 孔距" + name)]
        rules = {}
        for d in offsets:
            value = d["expected_mm"]
            if any(abs(round(x, 2) - x) > TOL for x in (size[j], value)):
                continue
            base, divisor = [rim["feature"] if rim else "外形 " + name], 2
            if abs(2 * value - size[j]) > TOL:
                span = centered_span(select.doc, spans, j, face.lo[j] + value, face.hi[j] - value)
                if span:
                    base.append(span)
                else:
                    other = next(
                        (
                            r
                            for r in offsets
                            if r["expected_mm"] < value and abs(r["expected_mm"] + value - size[j]) <= TOL
                        ),
                        None,
                    )
                    if not other:
                        continue
                    divisor = 1
                    base.append(other["feature"])
            rules[d["feature"]] = {"direction": j, "depends": base, "offset_mm": value, "divisor": divisor}
        if rules:
            line = symmetry_axis(select.doc, face, j)
            plan.update({key: {**rule, "centerline": line} for key, rule in rules.items()})
    return plan


def symmetry_axis(doc, face, j):
    center = face.lo.lerp(face.hi)
    model = doc.modelspace()
    reach = (face.hi - center)[1 - j] + 2.5 / face.scale
    delta = Vec2(0, reach) if j == 0 else Vec2(reach, 0)
    # Supersede local center marks on this line, not the orthogonal ones.
    for e in model.query('LINE[layer=="CENTER"]'):
        a, b = Vec2(e.dxf.start), Vec2(e.dxf.end)
        if (
            abs(a[j] - b[j]) < TOL
            and abs(a[j] - center[j]) < TOL
            and a.distance(center) <= reach
            and b.distance(center) <= reach
        ):
            model.delete_entity(e)
    return model.add_line(
        center - delta, center + delta, dxfattribs={"layer": "CENTER", "ltscale": 1 / face.scale}
    ).dxf.handle


def connect_centers(select):
    # Sharing one coordinate between different hole families needs a visible common axis.
    model = select.doc.modelspace()
    for name, points in select.located.items():
        for j in (0, 1):
            rows = {}
            for coord, group in group_stations(points, lambda t, j=j: t[0][j]).items():
                for pt, key, _ in group:
                    rows.setdefault((coord, key[1]), []).append((pt, key))
            for row in rows.values():
                if len(row) < 2:
                    continue
                row.sort(key=lambda t: t[0][1 - j])
                s = select.views[name].scale
                marks = []
                for pt, key in row:
                    edge = select.doc.entitydb[key[0]]
                    radius = edge.dxf.radius + abs(pt[1 - j] - edge.dxf.center[1 - j])
                    marks.append((pt, radius + 1.8 / s))
                if row[0][1][1] == "center" and len({r for _, r in marks}) == 1:
                    continue
                for (a, ra), (b, rb) in pairwise(marks):
                    unit = Vec2(0, 1) if not j else Vec2(1, 0)
                    start = a + unit * ra
                    end = b - unit * rb
                    if end[1 - j] > start[1 - j] + TOL:
                        model.add_line(start, end, dxfattribs={"layer": "CENTER", "ltscale": 1 / s})


def coincident_axes(select, front, other, j):
    """Share aligned coordinates only when a projected axis crosses every target center."""
    src, dest = select.views["front"], select.views[("top", "left")[j]]
    rows = []
    for spec in (front, other):
        ref = spec.get("_original", spec)
        pitch = spec.get("pitch")
        keys = [ref["edge_a"], ref["edge_b"]] if ref["point_a"] == "center" else [ref["edge_b"]]
        rows.append(pitch["circles"] if pitch else [keys])
    if len(rows[0][0]) != len(rows[1][0]):
        return []
    links = []
    for i, handle in enumerate(rows[0][0]):
        projected = select.axis_witness(src, dest, j, handle)
        if not projected:
            return []
        link = {"axis": projected[1], "centers": [row[i] for row in rows[1]]}
        if not covers(select.doc, link):
            return []
        links.append(link)
    return links


def covers(doc, link):
    axis = link["axis"]
    verify_axis(doc, axis)
    line = doc.entitydb[axis["axis_handle"]]
    j = axis["direction"]
    lo, hi = sorted((line.dxf.start[1 - j], line.dxf.end[1 - j]))
    for h in link["centers"]:
        pt = witness(doc.entitydb[h], "center")
        if abs(pt[j] - line.dxf.start[j]) > TOL or not lo - TOL <= pt[1 - j] <= hi + TOL:
            return False
    return True


def aligned_plan(select, symmetric=()):
    stations = {}
    plan = {}
    for item in select.items:
        ref = item.get("_original", item)
        if not item["feature"].startswith("holes/") or not item["feature"].endswith(
            (" 定位X", " 孔距X", " 定位Y", " 孔距Y")
        ):
            continue
        j = int(ref["kind"] == "vertical")
        pts, _ = support(select.doc, ref)
        key = j, tuple(round(p[j], 6) for p in pts)
        stations.setdefault(key, {})[ref["view"]] = item
    for (j, _), pair in stations.items():
        name = ("top", "left")[j]
        if "front" not in pair or name not in pair:
            continue
        front, other = pair["front"], pair[name]
        links = coincident_axes(select, front, other, j)
        if links:
            if "_original" in other:
                other.update(other.pop("_original"))
                other.pop("axes")
            plan[front["feature"]] = {"depends": [other["feature"]], "links": links}
    # A projected bore axis and a hole seen head-on can land on the same
    # station in any target view. Verify the actual datum and axis span.
    direct = {}

    def station_key(ref):
        j = int(ref["kind"] == "vertical")
        pts, _ = support(select.doc, ref)
        return (ref["view"], j, *(round(p[j], 6) for p in pts))

    offsets = [
        item for item in select.items
        if item["feature"].startswith("holes/") and item["feature"].endswith((" 定位X", " 定位Y"))
    ]
    for item in offsets:
        face = item.get("_original", item)
        if face["point_b"] == "center" and item["feature"] not in plan:
            direct[station_key(face)] = item
    for item in offsets:
        if len(item.get("axes", [])) != 1 or item["feature"] in plan:
            continue
        face = direct.get(station_key(item))
        if face is None or face["feature"] in plan:
            continue
        link = {"axis": item["axes"][0], "centers": [face.get("_original", face)["edge_b"]]}
        if covers(select.doc, link):
            if "_original" in face:
                face.update(face.pop("_original"))
                face.pop("axes")
            plan[item["feature"]] = {"depends": [face["feature"]], "links": [link]}
    # A slot and a bore can share a station. Require the same original
    # view, datum and direction, and draw the actual common centreline.
    for slot in select.items:
        if slot.get("point_b") != "slot_center" or slot.get("point_a") == "slot_center":
            continue
        j = int(slot["kind"] == "vertical")
        ends, _ = support(select.doc, slot)
        key = j, tuple(round(p[j], 6) for p in ends)
        hole = stations.get(key, {}).get(slot["view"])
        if (
            not hole
            or hole.get("pitch")
            or not hole["feature"].endswith((" 定位X", " 定位Y"))
            or hole["feature"] in symmetric
            or slot["feature"] in symmetric
        ):
            continue
        ref = hole.get("_original", hole)
        pt = witness(select.doc.entitydb[ref["edge_b"]], "center")
        if pt.distance(ends[1]) < TOL:
            continue
        view = select.views[slot["view"]]
        link = select.doc.modelspace().add_line(
            pt, ends[1], dxfattribs={"layer": "CENTER", "ltscale": 1 / view.scale}
        )
        base = plan.get(hole["feature"], {"depends": [hole["feature"]]})
        plan[slot["feature"]] = {**base, "slot_link": link.dxf.handle, "bore": ref["edge_b"], "direction": j}
    return plan


def verify_derived(doc, records, derived):
    by_name = {r["feature"]: r for r in records}
    for d in derived:
        deps = [by_name[name] for name in d["depends"]]
        if d.get("links") or d.get("slot_link"):
            ref = d["reference"]
            points, measured = support(doc, ref)
            if d.get("slot_link"):
                axis = doc.entitydb[d["slot_link"]]
                bore = witness(doc.entitydb[d["bore"]], "center")
                if (
                    axis.dxf.layer != "CENTER"
                    or axis.dxftype() != "LINE"
                    or bore.distance(axis.dxf.start) > TOL
                    or points[1].distance(axis.dxf.end) > TOL
                    or abs(bore[d["direction"]] - points[1][d["direction"]]) > TOL
                ):
                    raise ValueError("孔和槽的定位中心线未对正。")
            if ref.get("pitch"):
                verify_pitch(doc, ref, measured)
            if abs(measured - deps[0]["measured_mm"]) > TOL or not all(
                covers(doc, link) for link in d.get("links", [])
            ):
                raise ValueError("共同孔位尺寸的投影或中心线不一致。")
            d.update(verified=True, formula="共用孔轴位置 " + deps[0]["displayed"][0])
            continue
        vals = [float(r["displayed"][0].split("(=")[-1].rstrip(")").removeprefix("Ø")) for r in deps]
        a, b = support(doc, d["reference"])[0]
        j = d["direction"]
        line = doc.entitydb[d["centerline"]]
        result = (vals[0] - sum(vals[1:])) / d["divisor"]
        if (
            abs(result - d["offset_mm"]) > TOL
            or abs(abs(b[j] - a[j]) - result) > TOL
            or abs(line.dxf.start[j] - line.dxf.end[j]) > TOL
            or abs(witness(line, "axis")[j] - a[j] - vals[0] / 2) > TOL
        ):
            raise ValueError("依赖的标注、对称中心线与模型位置无法互相复算。")
        expr = f"{vals[0]:.2f}" if len(vals) == 1 else f"({vals[0]:.2f} - {vals[1]:.2f})"
        d["formula"] = expr + (" / 2" if d["divisor"] == 2 else "") + f" = {result:.2f}"
        d["verified"] = True
