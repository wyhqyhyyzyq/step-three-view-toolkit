"""Select non-redundant witnesses from actual projected curves. No raster measurements."""

from collections import Counter, defaultdict

from annotation import EXTREMA, TOL, display_deg, on_arc, support, witness
from compact import stations_with_pitch
from ezdxf.math import Vec2, Vec3
from machining import bolt_circle, boss, cylinders, outer_diameter, through_step
from recognition import projected


class View:
    def __init__(self, doc, geo, name, meta):
        self.name = name
        self.geo = geo
        self.scale = meta["scale"]
        self.origin = Vec2(meta["view_origins_paper_mm"][name]) / self.scale
        self.edges = [doc.entitydb[e["dxf_handle"]] for e in geo["visible"]]
        self.circles = [e for e in self.edges if e.dxftype() == "CIRCLE"]
        self.arcs = [e for e in self.edges if e.dxftype() == "ARC"]
        self.points = []
        for edge in self.edges:
            kind = edge.dxftype()
            for pos in [] if kind == "CIRCLE" else ["start", "end"]:
                self.points.append((witness(edge, pos), edge.dxf.handle, pos))
            if kind in ("CIRCLE", "ARC"):
                for key, deg in EXTREMA.items():
                    if on_arc(edge, deg):
                        self.points.append((witness(edge, key), edge.dxf.handle, key))
            if edge.dxftype() == "LWPOLYLINE":
                pts = [Vec2(p) for p in edge.vertices_in_wcs()]
                indices = {f(range(len(pts)), key=lambda i: pts[i][j]) for f in (min, max) for j in (0, 1)}
                for i in sorted(indices - {0, len(pts) - 1}):
                    self.points.append((pts[i], edge.dxf.handle, f"vertex:{i}"))
        coordinates = [p for p, _, _ in self.points]
        self.lo, self.hi = (
            Vec2(fn(p.x for p in coordinates), fn(p.y for p in coordinates)) for fn in (min, max)
        )
        self.bounds = [s * self.scale for s in (*self.lo, *self.hi)]

    def point(self, xyz):
        return self.origin + Vec2(projected(self.geo, xyz))

    def support_at(self, j, val, side):
        # Select an actual endpoint on the same side as the intended dimension.
        choices = [r for r in self.points if abs(r[0][j] - val) < TOL]
        if not choices:
            return None
        _, h, k = max(choices, key=lambda r: side * r[0][1 - j])
        return h, k

    def circle(self, p, d):
        return next(
            (
                e
                for e in self.circles
                if Vec2(e.dxf.center).distance(p) < TOL and abs(2 * e.dxf.radius - d) < TOL
            ),
            None,
        )

    def bore_circle(self, p, d):
        # Only the recognizer's diameter is rounded. Never relax the DXF tolerance.
        candidates = [
            e
            for e in self.circles
            if Vec2(e.dxf.center).distance(p) < TOL and abs(2 * e.dxf.radius - d) <= 0.000005 + 1e-9
        ]
        return candidates[0] if len(candidates) == 1 else None


def ref(point, k):
    h, loc, *other = point
    r = {"edge_" + k: h, "point_" + k: loc}
    if other:
        r["pair_" + k] = other[0]
    return r


# Every overall length has two possible first-angle views. The same mapping
# drives both load balancing and retries after a paper-space collision.
SPAN_VIEWS = {
    "外形 X": (("front", 0), ("top", 0)),
    "外形 Y": (("left", 1), ("front", 1)),
    "外形 Z": (("top", 1), ("left", 0)),
}


def alternatives(spec, views):
    feature = spec["feature"]
    if spec.get("other_wall"):
        wall = spec["other_wall"]
        yield {**spec, "edge_a": wall, "edge_b": wall, "sides": [1], "other_wall": spec["edge_a"]}
    for handle in spec.get("arc_handles", []):
        if handle != spec["edge_a"]:
            yield {**spec, "edge_a": handle}
    for other in spec.get("copies", []):
        copies = [r for r in spec["copies"] if r != other] + [{k: spec[k] for k in other}]
        alternative = {**spec, **other, "copies": copies}
        if spec.get("chamfer_edges"):
            alternative["chamfer_edges"] = [r["edge_a"] for r in [other, *copies]]
        yield alternative
    if spec.get("slot_ends") and abs(round(spec["expected_mm"] / 2, 2) * 2 - spec["expected_mm"]) < TOL:
        for h in spec["slot_ends"]:
            yield {
                "feature": feature.replace("槽宽", "槽端半径"),
                "view": spec["view"],
                "kind": "radius",
                "edge_a": h,
                "slot_ends": spec["slot_ends"],
                "count": len(spec["slot_ends"]),
                "sources": spec["sources"],
                "expected_mm": spec["expected_mm"] / 2,
                "plan_hints": spec["plan_hints"],
            }
    for name, j in SPAN_VIEWS.get("外形 X" if feature == "端面总长" else feature, ()):
        v = views[name]
        if abs(v.hi[j] - v.lo[j] - spec["expected_mm"]) > TOL:
            continue
        for side in (1, -1):
            a, b = (v.support_at(j, pt[j], side) for pt in (v.lo, v.hi))
            if a and b and (a, b) != ((spec["edge_a"], spec["point_a"]), (spec["edge_b"], spec["point_b"])):
                yield {
                    **spec,
                    "view": name,
                    "sides": [side],
                    "kind": ["horizontal", "vertical"][j],
                    **ref(a, "a"),
                    **ref(b, "b"),
                }


def centers(model, view, pt, rx, ry):
    s = view.scale
    for vec, length in [(Vec2(1, 0), rx), (Vec2(0, 1), ry)]:
        d = vec * (length + 1.8 / s)
        model.add_line(
            pt - d, pt + d, dxfattribs={"layer": "CENTER", "ltscale": min(1 / s, (length + 1.8 / s) / 8)}
        )


def hole_center(doc, view, point, params):
    radius = (params.get("cbore") or params)["diameter"] / 2
    centers(doc.modelspace(), view, point, radius, radius)


def profile_views(views, params):
    """A straight bevel or fillet must be seen down the extrusion axis."""
    axis = params.get("axis")
    if axis in ("x", "y", "z"):
        j = "xyz".index(axis)
        return [v for v in views.values() if abs(v.geo["normal_toward_viewer"][j]) > 1 - 1e-9]
    return [views["front"]] if "front" in views else []


class Selection:
    def __init__(self, doc, views, plan, axial_planes=()):
        self.axial_planes = axial_planes
        self.doc, self.views = doc, views
        self.items, self.gaps = [], []
        self.proposals = plan.get("dimensions", [])
        self.matched = set()
        self.located = defaultdict(list)
        self.hole_groups = []
        self.unseen_seats = []
        self.center_axes = {}
        self.repeats = {}

    def add(self, v, why, kind, refs, *, expected=None, parameters=(), sources=(), group=None, **options):
        if refs is None:
            self.gaps.append(why + " 缺少可见几何引用")
            return None
        item = {"view": v.name, "kind": kind, "feature": why, "sources": list(sources), **refs, **options}
        _, val = support(self.doc, item)
        if expected is not None and abs(val - expected) > TOL:
            self.gaps.append(why + " 特征值和投影实测不一致")
            return None
        # A planning hint never overrides an entity's actual measurement.
        hinted = [
            d["id"]
            for d in self.proposals
            if any(
                m.get("parameter") in parameters
                and isinstance(m.get("value"), (int, float))
                and abs(m["value"] - val) < TOL
                for m in d.get("measurements", [])
            )
        ]
        self.matched.update(hinted)
        item["plan_hints"] = hinted
        item["expected_deg" if kind == "angular" else "expected_mm"] = val
        if group:
            key = v.name, kind, why.split()[-1], group
            prior = self.repeats.setdefault(key, item)
            if prior is not item:
                prior["sources"].extend(sources)
                prior["count"] = len(prior["sources"])
                prior.setdefault("copies", []).append(refs)
                for field in ("chamfer_edges", "slot_ends"):
                    if prior.get(field):
                        prior[field].extend(item[field])
                return prior
        self.items.append(item)
        return item

    def linear(self, v, why, j, a, b, side, **kwargs):
        refs = {**ref(a, "a"), **ref(b, "b")} if a and b else None
        return self.add(v, why, ["horizontal", "vertical"][j], refs, sides=[side, -side], **kwargs)

    def overall(self, v, j, side, name):
        a = v.support_at(j, v.lo[j], side)
        b = v.support_at(j, v.hi[j], side)
        self.linear(v, name, j, a, b, side, parameters=("width.length", "depth.length", "height.length"))

    def envelope(self, round_axes=""):
        # Every overall span is true in two orthographic views. Use the less crowded
        # one, but only if there are real witnesses at both extremes.
        load = Counter(i["view"] for i in self.items)
        for label, choices in SPAN_VIEWS.items():
            if label[-1] in round_axes:
                continue
            for name, j in sorted(choices, key=lambda choice: load[choice[0]]):
                side = -1 if label == "外形 Z" and name == "top" else 1
                v = self.views[name]
                if v.support_at(j, v.lo[j], side) and v.support_at(j, v.hi[j], side):
                    self.overall(v, j, side, label)
                    load[name] += 1
                    break
            else:
                self.gaps.append(label + " 未找到可见的极值参考点")

    def locate(self, v, point, key, feature):
        self.located[v.name].append((point, key, feature))

    def axis_witness(self, source, v, source_axis, handle):
        # The top and left views share depth along opposite signed screen axes.
        basis = ("screen_right", "screen_up")
        direction = Vec3(source.geo[basis[source_axis]])
        for index, key in enumerate(basis):
            dot = direction.dot(v.geo[key])
            if abs(dot) > 1 - 1e-9:
                j = index
                sense = 1 if dot > 0 else -1
                break
        else:
            return None
        circle = self.doc.entitydb[handle]
        center = sense * (circle.dxf.center[source_axis] - source.origin[source_axis])
        r = circle.dxf.radius
        if (v.name, handle) in self.center_axes:
            return self.center_axes[v.name, handle]
        sides = []
        for sign in [-1, 1]:
            values = []
            for edge in v.geo["visible"] + v.geo["hidden"]:
                if edge["type"] != "line":
                    continue
                a, b = edge["points"]
                if max(abs(pt[j] - center - sign * r) for pt in (a, b)) < TOL:
                    values.append((min(a[1 - j], b[1 - j]), max(a[1 - j], b[1 - j]), edge["dxf_handle"]))
            sides.append(values)
        spans = [
            (a, b, h, k)
            for a, b, h in sides[0]
            for lo, hi, k in sides[1]
            if abs(a - lo) < TOL and abs(b - hi) < TOL and b - a > TOL
        ]
        # An intersecting bore can interrupt just one tangent. Both end
        # stations still have to agree with the continuous opposite side.
        if not spans and sorted(map(len, sides)) == [1, 2]:
            whole, split = sorted(sides, key=len)
            a, b, h = whole[0]
            (lo, u, k), (restart, hi, last_handle) = sorted(split)
            if abs(a - lo) < TOL and abs(b - hi) < TOL and lo < u < restart < hi:
                spans.append((a, b, h, k, last_handle))
        if not spans:
            return None
        a, b, *handles = max(spans, key=lambda r: r[1] - r[0])

        def point(x):
            return v.origin + Vec2(x, center) if j else v.origin + Vec2(center, x)

        m = self.doc.modelspace()
        axis = m.add_line(
            point(a - 1.8 / v.scale),
            point(b + 1.8 / v.scale),
            dxfattribs={"layer": "CENTER", "ltscale": min(1 / v.scale, (b - a + 3.6 / v.scale) / 16)},
        )
        result = (
            (axis.dxf.handle, "axis"),
            {
                "circle": handle,
                "tangents": handles,
                "coordinate_mm": center,
                "direction": j,
                "axis_handle": axis.dxf.handle,
                "circle_origin_mm": source.origin[source_axis],
                "circle_direction": source_axis,
                "coordinate_sign": sense,
                "axis_origin_mm": v.origin[j],
            },
        )
        self.center_axes[v.name, handle] = result
        return result

    def position(self, v, j, a, b, why, params, ids, spread):
        if spread and a:
            # Keep a bore's own position on the face when the aligned projection is full.
            on_face = sum(
                i["kind"] == ["horizontal", "vertical"][j] and i["view"] == v.name for i in self.items
            )
            for other in self.views.values():
                if other is v:
                    continue
                last = self.axis_witness(v, other, j, b[0])
                if not last:
                    continue
                axis = last[1]["direction"]
                busy = sum(
                    i["kind"] == ["horizontal", "vertical"][axis] and i["view"] == other.name
                    for i in self.items
                )
                if not axis and other.name == "top" and busy >= 4 and busy > on_face + 1:
                    break
                sense = last[1]["coordinate_sign"]
                references = [last[1]]
                if a[1] == "center":
                    first = self.axis_witness(v, other, j, a[0])
                    if not first:
                        continue
                    p = first[0]
                    references.insert(0, first[1])
                else:
                    bound = (other.lo if sense > 0 else other.hi)[axis]
                    if abs(sense * (v.lo - v.origin)[j] - (bound - other.origin[axis])) > TOL:
                        continue
                    p = other.support_at(axis, bound, -1)
                if p:
                    item = self.linear(
                        other, why, axis, p, last[0], -1, parameters=params, sources=ids, axes=references
                    )
                    if item:
                        item["_original"] = {
                            "view": v.name,
                            "kind": ["horizontal", "vertical"][j],
                            "sides": [1, -1],
                            **ref(a, "a"),
                            **ref(b, "b"),
                        }
                    return item
        return self.linear(v, why, j, a, b, -1, parameters=params, sources=ids)

    def location_dims(self):
        family = {r["id"]: i for i, g in enumerate(self.hole_groups) for r, *_ in g}
        for name, points in self.located.items():
            v = self.views[name]
            for j in (0, 1):
                stations = defaultdict(list)
                for pt, key, fid in points:
                    stations[round(pt[j], 6)].append((pt, key, fid))
                prev = None
                prior_holes = None
                for rows, pitch in stations_with_pitch(stations, j, family):
                    pt, k, fid = min(rows, key=lambda r: r[0][1 - j])
                    side = -1
                    a = v.support_at(j, v.lo[j], side)
                    params = ("location.length.x", "location.length.y", "location_slot.length")
                    why = "定位"
                    if fid.startswith("holes/"):
                        prev = prior_holes
                        prior_holes = rows
                    else:
                        prev = None
                    if prev:
                        # Prefer an explicit pitch only where two real centers share a line.
                        candidates = [
                            (p, q) for p in prev for q in rows if abs(p[0][1 - j] - q[0][1 - j]) < TOL
                        ]
                        proposed = any(
                            m["parameter"].startswith("grid_pitch.")
                            and abs(m["value"] - (pt[j] - prev[0][0][j])) < TOL
                            for d in self.proposals
                            for m in d.get("measurements", [])
                        )
                        # A projected rectangular grid remains a grid after rigid rotation,
                        # even if the planner cannot name its file-space axes.
                        grid = len(candidates) > 1 and len(candidates) == len(rows) == len(prev)
                        if pitch:
                            candidates = [(p, q) for p, q in candidates if p[1][0] == pitch["circles"][0][0]]
                        if (proposed or grid or pitch) and candidates:
                            before, now = min(candidates, key=lambda pair: pair[0][0][1 - j])
                            pt, k, fid = now
                            a = before[1]
                            params = ("grid_pitch.length.row", "grid_pitch.length.col")
                            why = "孔距"
                    item = self.position(
                        v,
                        j,
                        a,
                        k,
                        f"{fid} {why}{'XY'[j]}",
                        params,
                        pitch["sources"] if pitch else [row[2] for row in rows],
                        fid.startswith("holes/") and (len(points) > 1 or j == 1),
                    )
                    if item and pitch:
                        item["pitch"] = pitch
                    if item and k[1] == "slot_center" and len(rows) > 1:
                        item["aligned_slots"] = [ref(key, "b") for _, key, _ in rows]

    def holes(self, records, bands=()):
        groups = defaultdict(list)
        for row in records:
            p = row["parameters"]
            key = row["id"]
            if row["family"] != "holes":
                continue
            for v in self.views.values():
                if abs(Vec3(p["axis"]).dot(v.geo["normal_toward_viewer"])) < 1 - 1e-9:
                    continue
                point = v.point(p["location"])
                edge = v.bore_circle(point, p["diameter"])
                if edge is None:
                    continue
                p = {**p, "diameter": 2 * edge.dxf.radius}
                if p.get("cbore"):
                    outer = v.bore_circle(point, p["cbore"]["diameter"])
                    if outer:
                        p["cbore"] = {**p["cbore"], "diameter": 2 * outer.dxf.radius}
                row = {**row, "parameters": p}
                if p.get("csink") or p.get("spotface"):
                    self.gaps.append(key + " 沉头或锪平面另核")
                cb = p.get("cbore") or {}
                signature = (
                    v.name,
                    round(p["diameter"], 7),
                    tuple(round(a, 7) for a in p["axis"]),
                    p["bottom"],
                    p["depth"],
                    round(cb["diameter"], 7) if cb else None,
                    cb.get("depth"),
                    key if p.get("csink") or p.get("spotface") else None,
                )
                groups[signature].append((row, v, point, edge))
                break
            else:
                self.gaps.append(key + " 未找到沿孔轴的等径可见整圆，需辅助视图")
        for items in groups.values():
            row, v, point, edge = items[0]
            p = row["parameters"]
            ids = [item[0]["id"] for item in items]
            if len({e.dxf.handle for _, _, _, e in items}) != len(items):
                self.gaps.append("同轴重叠孔需确认数量和入口 " + str(ids))
                continue
            self.hole_groups.append(items)
            bore = self.add(
                v,
                ids[0] + " 孔径",
                "diameter",
                {"edge_a": edge.dxf.handle},
                expected=p["diameter"],
                parameters=("bore.diameter",),
                sources=ids,
                count=len(items),
            )
            cb = p.get("cbore")
            if cb:
                outer = v.circle(point, cb["diameter"])
                label = ids[0] + " 沉孔直径"
                if outer:
                    self.add(
                        v,
                        label,
                        "diameter",
                        {"edge_a": outer.dxf.handle},
                        expected=cb["diameter"],
                        parameters=("counterbore.diameter",),
                        sources=ids,
                        count=len(items),
                    )
                else:
                    # A back seat can be invisible here. It is only a request
                    # for a real section, never a dimension on a hidden edge.
                    self.unseen_seats.append(
                        {
                            "feature": label,
                            "expected_mm": cb["diameter"],
                            "sources": ids,
                            "count": len(items),
                            "plan_hints": [],
                        }
                    )
            if bolt_circle(self, items, bands, bore):
                continue
            for r, view, pt, e in items:
                self.locate(view, pt, (e.dxf.handle, "center"), r["id"])
                hole_center(self.doc, view, pt, r["parameters"])

    def slot(self, row):
        p, fid = row["parameters"], row["id"]
        if not p.get("end_radius") or not p.get("end_lo") or not p.get("end_hi"):
            return False
        for v in self.views.values():
            a, b = v.point(p["end_lo"]), v.point(p["end_hi"])
            j = int(abs((b - a).y) > abs((b - a).x))
            if abs(a[1 - j] - b[1 - j]) > TOL or abs(abs(a[j] - b[j]) - p["length"]) > TOL:
                continue
            a, b = sorted([a, b], key=lambda p: p[j])
            r = p["width"] / 2
            u = Vec2(0, 1) if j else Vec2(1, 0)
            arcs = []
            for pos, deg in ((a + u * r, 180 + 90 * j), (b - u * r, 90 * j)):
                arcs.append(
                    next(
                        (
                            e
                            for e in v.arcs
                            if Vec2(e.dxf.center).distance(pos) < TOL
                            and abs(e.dxf.radius - r) < TOL
                            and on_arc(e, deg)
                            and abs((e.dxf.end_angle - e.dxf.start_angle) % 360 - 180) < TOL
                        ),
                        None,
                    )
                )
            if not all(arcs):
                continue
            h, k = [e.dxf.handle for e in arcs]
            group = (j, round(a[j], 6), round(b[j], 6), r, p.get("d_lo"), p.get("d_hi"))
            self.linear(
                v,
                fid + " 槽长",
                j,
                (h, ["west", "south"][j]),
                (k, ["east", "north"][j]),
                1,
                expected=p["length"],
                parameters=("slot_length.length",),
                group=group,
                sources=[fid],
            )
            self.linear(
                v,
                fid + " 槽宽",
                1 - j,
                (k, ["south", "west"][j]),
                (k, ["north", "east"][j]),
                1,
                expected=p["width"],
                parameters=("slot_width.length",),
                group=group,
                slot_ends=[h, k],
                sources=[fid],
            )
            pt = a.lerp(b)
            centers(self.doc.modelspace(), v, pt, *([r, p["length"] / 2] if j else [p["length"] / 2, r]))
            self.locate(v, pt, (h, "slot_center", k), fid)
            return True
        return False

    def bevel(self, row):
        p, fid = row["parameters"], row["id"]
        if not p.get("at") or not p.get("corner") or p.get("turned"):
            return False
        return any(self.bevel_view(v, p, fid) for v in profile_views(self.views, p))

    def bevel_view(self, v, p, fid):
        at = v.point(p["at"])
        for e in v.edges:
            if e.dxftype() != "LINE":
                continue
            a, b = witness(e, "start"), witness(e, "end")
            if a.lerp(b).distance(at) > 0.001 or min(abs((b - a).x), abs((b - a).y)) < TOL:
                continue
            dx, dy = abs((b - a).x), abs((b - a).y)
            # Quiddity stores the two leg hints to 0.001 mm. Use the
            # unrounded projected line for both the angle and the length.
            if any(
                abs(m - n) > 0.0005 + TOL
                for m, n in zip(
                    sorted((dx, dy)), sorted((p.get("leg1") or 0, p.get("leg2") or 0)), strict=True
                )
            ):
                continue
            j = int(dx > dy + TOL)
            for other in v.edges:
                if other == e or other.dxftype() != "LINE":
                    continue
                c, d = witness(other, "start"), witness(other, "end")
                if min(a.distance(c), a.distance(d), b.distance(c), b.distance(d)) > TOL:
                    continue
                if abs((c - d)[j]) > TOL:
                    continue
                spec = {"edge_a": other.dxf.handle, "edge_b": e.dxf.handle, "extension": True}
                value = support(self.doc, {**spec, "kind": "angular"})[1]
                if display_deg(value) != display_deg(p["angle"]):
                    continue
                if any(
                    e.dxf.handle in item.get("chamfer_edges", [])
                    or (item["feature"].endswith(" 倒角边长") and item["edge_a"] == e.dxf.handle)
                    for item in self.items
                ):
                    self.gaps.append(fid + " 倒角投影与已标边重合，数量需复核")
                    return True
                # The marker is rounded. Only exact geometry can authorize a C symbol.
                chamfer = (
                    abs(dx - dy) <= TOL
                    and abs(p["angle"] - 45) <= TOL
                    and all(abs(dx - (p.get(leg) or 0)) <= TOL for leg in ("leg1", "leg2"))
                    and abs(value - 45) <= TOL
                )
                group = (chamfer, round(dx, 6), round(dy, 6), p["angle"])
                if not chamfer:
                    self.add(v, fid + " 角度", "angular", spec, expected=value, sources=[fid], group=group)
                handle = e.dxf.handle
                self.linear(
                    v,
                    fid + " 倒角边长",
                    j,
                    (e.dxf.handle, "start"),
                    (e.dxf.handle, "end"),
                    1 if at[1 - j] > v.lo.lerp(v.hi)[1 - j] else -1,
                    parameters=("chamfer.length",),
                    sources=[fid],
                    chamfer_edges=[handle] if chamfer else [],
                    group=group,
                )
                return True
        return False

    def tube_path(self, front, path):
        m = self.doc.modelspace()
        attr = {"layer": "CENTER", "ltscale": 1 / front.scale}
        radii = defaultdict(list)
        for segment in path["segments"]:
            start, end = [front.point(p) for p in segment["ends"]]
            if "bend_radius" not in segment:
                if start.distance(end) > TOL:
                    m.add_line(start, end, dxfattribs=attr)
                continue
            c = front.point(segment["center"])
            r = segment["bend_radius"]
            if (
                max(abs(p.distance(c) - r) for p in (start, end)) > TOL
                or abs(Vec3(segment["normal"]).dot(front.geo["normal_toward_viewer"])) < 1 - 1e-9
            ):
                self.gaps.append("非共面折弯需按真实弯曲平面另取视向")
                continue
            a, b = (start - c).angle_deg, (end - c).angle_deg
            if abs((b - a) % 360 - segment["sweep_deg"]) > TOL:
                a, b = b, a
            if abs((b - a) % 360 - segment["sweep_deg"]) > TOL:
                self.gaps.append("圆弧投影与中心线转角不符")
                continue
            arc = m.add_arc(c, r, a, b, dxfattribs=attr)
            radii[round(r, 7)].append((arc.dxf.handle, segment["face"]))
        for radius, edges in radii.items():
            self.add(
                front,
                "中心线弯曲半径",
                "radius",
                {"edge_a": edges[0][0]},
                expected=radius,
                count=len(edges),
                sources=[f"torus/{n}" for _, n in edges],
            )

    def fillets(self, rows):
        seen = set()
        groups = defaultdict(list)
        for row in rows:
            if row["family"] != "fillets":
                continue
            p = row["parameters"]
            found = []
            for v in profile_views(self.views, p) if p.get("at") and p.get("radius") else []:
                at = v.point(p["at"])
                for arc in v.arcs:
                    dist = at - Vec2(arc.dxf.center)
                    # The recogniser rounds its marker point; the radius and actual reference
                    # are checked from the ARC, never measured from this hint.
                    if (
                        abs(dist.magnitude - arc.dxf.radius) < 0.002
                        and abs(arc.dxf.radius - p["radius"]) < TOL
                        and on_arc(arc, dist.angle_deg)
                    ):
                        found.append((v, arc))
            if len(found) != 1 or found[0][1].dxf.handle in seen:
                self.gaps.append(row["id"] + " 圆角需核投影")
                continue
            v, arc = found[0]
            seen.add(arc.dxf.handle)
            groups[v.name, round(arc.dxf.radius, 7), p.get("side")].append((arc.dxf.handle, row["id"]))
        for (name, r, _), edges in groups.items():
            self.add(
                self.views[name],
                edges[0][1] + " 圆角",
                "radius",
                {"edge_a": edges[0][0]},
                expected=r,
                count=len(edges),
                sources=[i for _, i in edges],
                arc_handles=[h for h, _ in edges],
                parameters=("fillet.radius",),
            )

    def axial(self, path, section):
        front = self.views["front"]
        side = self.views["left"]
        self.overall(
            self.views["top"] if path or section else front, 0, 1, "端缘跨度 X" if path else "端面总长"
        )
        if path:
            self.overall(front, 1, -1, "端缘跨度 Y")
            self.tube_path(front, path)
            for key, title in (("outer_diameter", "外径"), ("inner_diameter", "内径")):
                d = path[key]
                if d:
                    edge = next((e for e in side.circles if abs(e.dxf.radius * 2 - d) < TOL), None)
                    self.add(
                        side, title, "diameter", {"edge_a": edge.dxf.handle} if edge else None, expected=d
                    )
            return
        seen = set()
        for e in sorted(side.circles, key=lambda c: c.dxf.radius, reverse=True):
            d = e.dxf.radius * 2
            if round(d, 7) in seen:
                continue
            seen.add(round(d, 7))
            self.add(
                side,
                "轴向端视直径 " + e.dxf.handle,
                "diameter",
                {"edge_a": e.dxf.handle},
                parameters=("od.diameter", "step.diameter", "bore.diameter"),
            )
        if not seen:
            self.gaps.append("轴向端视未取得完整圆")
        levels = sorted(
            {
                round(p[0].x, 7)
                for p in front.points
                if front.lo.x + TOL < p[0].x < front.hi.x - TOL
                and any(abs(pos + front.origin.x - p[0].x) < TOL for pos, _ in self.axial_planes)
            }
        )
        ok_ends = [
            side
            for side in (-1, 1)
            if any(
                abs(z + front.origin.x - (front.hi.x if side > 0 else front.lo.x)) < TOL
                for z, _ in self.axial_planes
            )
        ]
        if levels and not ok_ends:
            self.gaps.append("轴肩缺少平端面基准")
        for i, x in enumerate(levels if ok_ends else ()):
            side_choice = min(ok_ends, key=lambda s: abs(x - (front.hi.x if s > 0 else front.lo.x)))
            other = self.views["top"] if i % 2 else front
            at = x - front.origin.x + other.origin.x
            v = other if other.support_at(0, at, -1) else front
            a = v.support_at(0, v.hi.x if side_choice > 0 else v.lo.x, -1)
            b = v.support_at(0, x - front.origin.x + v.origin.x, -1)
            self.linear(v, "轴肩 " + str(i + 1), 0, a, b, -1, parameters=("step.length",))
        centers(self.doc.modelspace(), side, side.lo.lerp(side.hi), *(0.5 * (side.hi - side.lo)))
        for v in [front, self.views["top"]]:
            y = v.lo.lerp(v.hi).y
            self.doc.modelspace().add_line(
                (v.lo.x - 2 / v.scale, y),
                (v.hi.x + 2 / v.scale, y),
                dxfattribs={"layer": "CENTER", "ltscale": 1 / v.scale},
            )

    def select(self, records, axis, path, section, faces=()):
        if path or axis:
            self.axial(path, section)
            if axis:
                for row in records:
                    if row["family"] not in {
                        "holes",
                        "thin_wall_bodies",
                        "turned_bodies",
                        "turned_steps",
                        "risers",
                        "plates",
                    }:
                        self.gaps.append(row["id"] + " 轴向轮廓需专项复核")
            return
        bands = list(cylinders(faces))
        self.holes(records, bands)
        self.fillets(records)
        round_axes = outer_diameter(self, bands)
        for row in records:
            family = row["family"]
            if family == "bosses" and boss(self, row, bands):
                continue
            if family == "through_steps" and through_step(self, row):
                continue
            if family == "slots":
                if not self.slot(row):
                    self.gaps.append(row["id"] + " 槽的两端圆弧或真形未确定")
            elif family == "chamfers":
                if not self.bevel(row):
                    self.gaps.append(row["id"] + " 倒角真形与角度需另核")
            elif family not in {
                "holes",
                "risers",
                "hole_patterns",
                "step_levels",
                "fillets",
                "fillet_chains",
                "fillet_groups",
            }:
                self.gaps.append(row["id"] + " 特征需单独复核")
        self.location_dims()
        self.envelope(round_axes)
