"""Trial actual DIMENSION graphics. All clearances are sheet millimetres, never tolerances."""

from annotation import create, decoration, on_arc, support
from ezdxf import bbox
from ezdxf.math import Vec2
from shapely import STRtree, box
from shapely.affinity import rotate
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import unary_union


def rect(e, scale):
    b = bbox.extents([e], fast=True)
    return box(b.extmin.x * scale, b.extmin.y * scale, b.extmax.x * scale, b.extmax.y * scale)


def text_bounds(e, scale):
    if e.dxftype() != "MTEXT":
        return rect(e, scale)
    # Dimensions use middle-center MTEXT. Retain its orientation for narrow clearances.
    label = e.copy()
    label.dxf.rotation = 0
    shape = rect(label, scale)
    return rotate(shape, e.dxf.rotation, origin="center")


def stroke(e, scale):
    kind = e.dxftype()
    if kind == "LINE":
        pts = [e.dxf.start, e.dxf.end]
    elif kind in ("CIRCLE", "ARC"):
        pts = list(e.flattening(0.03 / scale))
    elif kind == "LWPOLYLINE":
        pts = list(e.vertices_in_wcs())
        if e.closed:
            pts.append(pts[0])
    else:
        return None
    return LineString([(p.x * scale, p.y * scale) for p in pts]) if len(pts) >= 2 else None


def geometry(dim, scale):
    lines, arrows, labels = [], [], []
    for v in dim.virtual_entities():
        if v.dxftype() in ("TEXT", "MTEXT"):
            labels.append(text_bounds(v, scale))
        elif v.dxftype() in ("INSERT", "SOLID"):
            for arrow in list(v.virtual_entities()) if v.dxftype() == "INSERT" else [v]:
                if arrow.dxftype() == "SOLID":
                    arrows.append(Polygon([(p.x * scale, p.y * scale) for p in arrow.wcs_vertices()]))
                else:
                    arrows.append(rect(arrow, scale))
        else:
            item = stroke(v, scale)
            if item is not None and item.length > 1e-6:
                lines.append(item)
    if len(labels) != 1 or not lines:
        raise ValueError("尺寸图形缺少唯一文字或尺寸线。")
    return labels[0], MultiLineString(lines), unary_union(arrows)


def overall_span(spec):
    label = spec.get("feature", "")
    return label.startswith("外形 ") or label in ("端面总长", "外圆直径")


def linear_candidates(spec, pts, scale, bounds, demand=0):
    axis = int(spec["kind"] == "vertical")
    x, y, u, v = bounds
    lo, hi = (x, u) if axis else (y, v)
    a, b = sorted(p[axis] * scale for p in pts)
    mid = (a + b) / 2
    prefix, suffix = decoration(spec)
    size = len(f"{prefix}{(b - a) / scale:.2f}{suffix}") * 2.8
    sides = spec.get("sides", [-1, 1])
    # Extend only the dimension line, never its model-space reference points.
    preferred = spec.get("outer_lane", 0)
    if preferred is True:
        preferred = min(6, max(3, 1 + demand // 2))
    elif "outer_lane" not in spec and overall_span(spec) and demand > 1:
        preferred = demand // 2
    lanes = sorted(range(9), key=lambda n: abs(preferred - n))
    for rank, step in enumerate(lanes):
        for order, side in enumerate(sides):
            offset = 10 + step * 7
            pos = lo - offset if side < 0 else hi + offset
            at = [pos, mid] if axis else [mid, pos]
            if pos < ([30, 48][1 - axis]) or pos > ([405, 262][1 - axis]):
                continue
            opts = [None] if b - a >= size + 7 else []
            # In a dense row the span itself can fit while centred text
            # collides with a view title. Keep both anchors and move text only.
            fallback = spec.get("feature", "").endswith((" 定位X", " 定位Y")) and b - a >= size + 18
            if b - a < size + 18 or fallback or spec.get("point_b") in ("axis", "center"):
                # Try both sides first, then leave an extra arrow length for
                # outside arrows. Some reversed witnesses force these outward.
                gaps = (2.5, 6.5, 10.5, 14.5)
                if spec["view"].startswith("section_"):
                    gaps += (21,)
                for gap in (6.5, 10.5, 2.5) if spec.get("chamfer_edges") else gaps:
                    inside = spec["view"].startswith("section_") and not axis and mid < 321
                    for how in (1, -1) if inside else (-1, 1):
                        along = a - gap - size * 0.5 if how < 0 else b + gap + size * 0.5
                        # GBT text is 3.5 mm. ezdxf anchors the leader 0.6 mm
                        # below its lower edge. Align this tail with the dimension.
                        delta = 3.5 / 2 + 0.6
                        opts.append([pos - delta, along] if axis else [along, pos + delta])
            for idx, text in enumerate(opts):
                cost = rank * 6 + order * 12 + idx * 1.5
                yield {"paper_at_mm": at, "text_at_mm": text}, cost + (90 if fallback and text else 0)


def radial_candidates(pts, scale, bounds, edge):
    c = pts[0] * scale
    r = edge.dxf.radius * scale
    x, y, u, v = bounds
    dirs = []
    for angle in range(15, 360, 15):
        if angle % 90 == 0 or not on_arc(edge, angle):
            continue
        vec = Vec2.from_deg_angle(angle)
        distance = min(
            (u - c.x if vec.x > 0 else c.x - x) / abs(vec.x),
            (v - c.y if vec.y > 0 else c.y - y) / abs(vec.y),
        )
        dirs.append((max(distance, r), angle, vec))
    for stretch in (0, 9, 18, 28):
        for distance, _, vec in sorted(dirs):
            length = max(distance + 11, r + 9) + stretch
            pos = c + vec * length
            if 29 < pos.x < 405 and 46 < pos.y < 265:
                yield {"paper_at_mm": list(pos)}, length * 0.25 + abs(abs(vec.x) - 0.7) * 4


def candidates(spec, doc, scale, bounds, demand=0):
    pts, _ = support(doc, spec)
    if spec["kind"] in ("horizontal", "vertical"):
        yield from linear_candidates(spec, pts, scale, bounds, demand)
    elif spec["kind"] == "angular":
        c, a, b = pts
        bisector = ((a - c).normalize() + (b - c).normalize()).normalize()
        angle = (a - c).angle_between(b - c)
        # Leave room near the vertex for the associated leg dimension.
        for n in (28, 22, 34, 16, 40, 46, 52):
            at = c * scale + bisector * n
            cost = abs(n - 28) * 0.25 + (12 if n * angle < 10 else 0)
            yield {"paper_at_mm": list(at)}, cost
            yield {"paper_at_mm": list(at), "angular_offset_mm": 10}, cost + 6
            # A shallow arc can pass through horizontal numerals. Move the
            # angular text with its own native leader, then check the ink again.
            if n in (16, 22, 28, 34):
                for sign in (-1, 1):
                    label = at + Vec2(17 if bisector.x > 0 else -17, sign * 7)
                    yield {"paper_at_mm": list(at), "angle_label_mm": list(label)}, 20 + n * 0.25
    else:
        yield from radial_candidates(pts, scale, bounds, doc.entitydb[spec["edge_a"]])


class Layout:
    def __init__(self, doc, scale, limits):
        self.scale = scale
        self.limits = limits
        self.demand = {}
        self.page = box(27.5, 45.5, 407.5, 264.5)
        self.labels = [box(*bounds) for bounds in limits.values()]
        self.ink = []
        self.spans = {}
        self.cuts = []
        obstacles = []
        for e in doc.modelspace():
            if e.dxftype() in ("TEXT", "MTEXT"):
                self.labels.append(text_bounds(e, scale))
            elif e.dxf.layer in (
                "OUTLINE",
                "SECTION",
                "CUT",
                "CENTER",
                "HIDDEN",
                "BREAK",
                "THREAD",
                "THREAD_END",
            ):
                line = stroke(e, scale)
                if line is not None:
                    obstacles.append(line)
                if e.dxf.layer == "CUT":
                    self.cuts.append(line if line is not None else rect(e, scale))
                    self.ink.append(self.cuts[-1])
        # Labels and their rulers must stay with their own view even where
        # they could physically fit in a neighbouring section.
        self.rows = {}
        if "top" in limits and "front" in limits:
            self.rows.update(front=(136, 264), top=(46, 122))
        headers = {
            e.dxf.text: e.dxf.align_point.y * scale
            for e in doc.modelspace().query("TEXT")
            if e.dxf.text.replace("—", "-") in ("A-A", "B-B", "C-C", "D-D", "E-E")
        }
        bottom = 46
        for code, height in sorted(headers.items(), key=lambda t: t[1]):
            self.rows["section_" + code[0]] = (bottom, height - 4)
            bottom = height + 5
        if headers and "left" in limits and "front" in limits:
            self.rows["left"] = (bottom, 264)
        self.n_fixed = len(limits)
        self.lines = STRtree(obstacles)
        self.refresh()

    def refresh(self):
        self.occupied = STRtree(self.labels)
        self.notes = STRtree(self.labels[self.n_fixed :])
        self.rulers = STRtree(self.ink)

    def assess(self, d):
        text, lines, arrows = geometry(d, self.scale)
        if not self.page.contains(text) or not self.page.covers(lines):
            return None
        if not arrows.is_empty and not self.page.covers(arrows):
            return None
        if any(
            cut.distance(lines) < 0.45 or (not arrows.is_empty and cut.distance(arrows) < 0.45)
            for cut in self.cuts
        ):
            return None
        if len(self.occupied.query(text.buffer(1.0), predicate="intersects")):
            return None
        if len(self.rulers.query(text.buffer(0.65), predicate="intersects")):
            return None
        if len(self.notes.query(lines.buffer(0.4), predicate="intersects")):
            return None
        if len(self.notes.query(arrows.buffer(0.65), predicate="intersects")):
            return None
        if not arrows.is_empty and len(self.rulers.query(arrows.buffer(-0.12), predicate="intersects")):
            return None
        # A rendered text box includes font descenders. Do not count its empty margin as ink.
        if lines.intersects(text.buffer(-0.6)) or arrows.intersects(text.buffer(-0.20)):
            return None
        crossings = len(self.lines.query(lines, predicate="crosses"))
        shared = 0
        for i in self.rulers.query(lines, predicate="intersects"):
            ix = self.ink[i].intersection(lines)
            if ix.length > 1.0 and self.ink[i].area > 0 and self.ink[i].buffer(-0.12).intersects(lines):
                return None
            shared += (45 if d.dimtype in (3, 4, 5) else 2) + min(ix.length, 8)
        return (crossings * 5 + shared + lines.length * 0.025, text, lines, arrows)

    def reserve(self, metric):
        _, text, lines, arrows = metric
        self.labels.append(text)
        self.ink.extend([lines, arrows])
        self.refresh()

    def ruler(self, doc, spec):
        if spec["kind"] not in ("horizontal", "vertical") or spec["view"].startswith("section_"):
            return None
        j = int(spec["kind"] == "vertical")
        pts, _ = support(doc, spec)
        a, b = sorted(p[j] * self.scale for p in pts)
        bounds = self.limits[spec["view"]]
        pos = spec["paper_at_mm"][1 - j]
        side = -1 if pos < bounds[1 - j] else 1
        return (spec["view"], j, side), (a, b, side * pos)

    def ordered(self, ruler):
        if ruler is None:
            return True
        key, (a, b, distance) = ruler
        for lo, hi, other in self.spans.get(key, ()):
            if abs((b - a) - (hi - lo)) < 1e-6:
                continue
            if lo <= a + 1e-6 and b <= hi + 1e-6 and distance >= other - 1e-6:
                return False
            if a <= lo + 1e-6 and hi <= b + 1e-6 and distance <= other + 1e-6:
                return False
        return True

    def remember(self, doc, item):
        ruler = self.ruler(doc, item)
        if ruler is not None:
            if not self.ordered(ruler):
                raise ValueError("同侧包含尺寸的内外顺序不符。")
            self.spans.setdefault(ruler[0], []).append(ruler[1])

    def place(self, doc, spec):
        best = None
        scale = self.scale
        # Rendering into a disposable block uses the actual font, arrows and extension lines.
        low, high = self.rows.get(spec["view"], (45.5, 264.5))
        demand = self.demand.get((spec["view"], spec["kind"]), 0)
        for args, cost in candidates(spec, doc, scale, self.limits[spec["view"]], demand):
            if spec["kind"] == "horizontal" and not low <= args["paper_at_mm"][1] <= high:
                continue
            label = args.get("text_at_mm")
            if label and spec["view"] == "left" and label[1] < low + 5:
                continue
            if best is not None and cost >= best[0]:
                continue
            item = {**spec, **args}
            if not self.ordered(self.ruler(doc, item)):
                continue
            dim = create(doc, item, scale)
            block = dim.dxf.geometry
            try:
                metric = self.assess(dim)
                if metric is not None and (best is None or metric[0] + cost < best[0]):
                    best = metric[0] + cost, item, metric
            finally:
                doc.modelspace().delete_entity(dim)
                doc.blocks.delete_block(block, safe=False)
        if best is None:
            return None
        _, item, metric = best
        dim = create(doc, item, scale)
        self.remember(doc, item)
        self.reserve(metric)
        return {**item, "dimension_handle": dim.dxf.handle, "text_box_paper_mm": list(metric[1].bounds)}

    def check_saved(self, doc, items):
        """Read actual dimension blocks. A soft layout penalty is not a clearance check."""
        lines = []
        for item in items:
            dim = doc.entitydb[item["dimension_handle"]]
            self.remember(doc, {**item, "paper_at_mm": Vec2(dim.dxf.defpoint) * self.scale})
            metric = self.assess(dim)
            if metric is None:
                raise ValueError(f"重新打开 DXF 后发现尺寸冲突 {item['dimension_handle']}。")
            self.reserve(metric)
            lines.append(metric[2])
        return leader_crossings(items, lines)


def leader_crossings(items, lines):
    """One record per crossing pair. Shared endpoints and linear/linear pairs are excluded."""
    tree = STRtree(lines)
    pairs = {
        tuple(sorted((i, int(j)))) for i, item in enumerate(items) if item["kind"] in ("radius", "diameter")
        for j in tree.query(lines[i], predicate="crosses") if i != j
    }
    hits = []
    for i, j in sorted(pairs):
        points = lines[i].intersection(lines[j])
        hits.append({
            "handles": [items[k]["dimension_handle"] for k in (i, j)],
            "features": [items[k]["feature"] for k in (i, j)],
            "displayed": [items[k]["displayed"] for k in (i, j)],
            "points_paper_mm": [[pt.x, pt.y] for pt in getattr(points, "geoms", [points])],
        })
    return hits
