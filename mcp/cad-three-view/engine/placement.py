"""Trial actual DIMENSION graphics. All clearances are sheet millimetres, never tolerances."""

from collections import Counter
from copy import copy
from math import ulp

from annotation import create, decoration, display_value, on_arc, support, verify
from ezdxf import bbox
from ezdxf.addons.drawing import RenderContext
from ezdxf.math import Vec2
from shapely import STRtree, box, linestrings
from shapely.affinity import rotate
from shapely.geometry import LineString, MultiLineString, Point, Polygon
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


def stroke(e, scale, sagitta=0.03):
    kind = e.dxftype()
    if kind == "LINE":
        pts = [e.dxf.start, e.dxf.end]
    elif kind in ("CIRCLE", "ARC"):
        pts = list(e.flattening(sagitta / scale))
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


def linear_candidates(spec, pts, scale, bounds, demand=0, *, refine=False, lane=None):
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
    steps = (n / 7 for n in range(57)) if refine else range(9)
    lanes = sorted(steps, key=lambda n: abs(preferred - n))
    if lane is not None:
        side, position = lane
        if side not in sides:
            return
        sides, lanes = [side], [0]
    for rank, step in enumerate(lanes):
        for order, side in enumerate(sides):
            offset = 10 + step * 7
            pos = position if lane is not None else (lo - offset if side < 0 else hi + offset)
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
                gaps = (2.5, 6.5, 10.5, 14.5) + ((18.5, 22.5) if refine else ())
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
                cost = rank * 6 / (7 if refine else 1) + order * 12 + idx * 1.5
                yield {"paper_at_mm": at, "text_at_mm": text}, cost + (90 if fallback and text else 0)


def radial_candidates(pts, scale, bounds, edge, refine=False):
    c = pts[0] * scale
    r = edge.dxf.radius * scale
    x, y, u, v = bounds
    dirs = []
    # Only after the ordinary search fails. Short true arcs can fall between 15° rays.
    angles = range(5, 360, 5) if refine else range(15, 360, 15)
    if refine and edge.dxftype() == "ARC":
        start = edge.dxf.start_angle
        span = (edge.dxf.end_angle - start) % 360
        angles = [(start + span * n / 48) % 360 for n in range(1, 48)]
    for angle in angles:
        if min(angle % 90, 90 - angle % 90) < 1e-7 or not on_arc(edge, angle):
            continue
        for inward in (False, True) if refine and edge.dxftype() == "ARC" else (False,):
            vec = Vec2.from_deg_angle(angle) * (-1 if inward else 1)
            distance = min(
                (u - c.x if vec.x > 0 else c.x - x) / abs(vec.x),
                (v - c.y if vec.y > 0 else c.y - y) / abs(vec.y),
            )
            dirs.append((max(distance, r), angle, inward, vec))
    for stretch in (-7, -4, 0, 4, 8, 12, 16, 20, 24, 28) if refine else (0, 9, 18, 28):
        for distance, _, inward, vec in sorted(dirs):
            length = max(distance + 11 + stretch, r + 9 + max(0, stretch))
            pos = c + vec * length
            if 29 < pos.x < 405 and 46 < pos.y < 265:
                args = {"paper_at_mm": list(pos)}
                if refine:
                    args["center_side"] = inward
                yield args, length * 0.25 + abs(abs(vec.x) - 0.7) * 4


def candidates(spec, doc, scale, bounds, demand=0, *, refine=False):
    pts, _ = support(doc, spec)
    if spec["kind"] in ("horizontal", "vertical"):
        yield from linear_candidates(spec, pts, scale, bounds, demand, refine=refine)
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
        yield from radial_candidates(pts, scale, bounds, doc.entitydb[spec["edge_a"]], refine)


class VisibleInk:
    """Sheet mm. Test full printed circles and the centreline of other visible edges."""

    def __init__(self, doc, scale):
        self.edges, self.circles = [], []
        shapes, bounds = [], []
        context = RenderContext(doc)
        for e in doc.modelspace():
            if e.dxf.layer not in ("OUTLINE", "SECTION", "BREAK", "THREAD", "THREAD_END"):
                continue
            if not context.resolve_visible(e):
                continue
            shape = stroke(e, scale, 0.0005)
            if shape is not None:
                self.edges.append(e)
                shapes.append(shape)
            if e.dxftype() == "CIRCLE":
                c = Vec2(e.ocs().to_wcs(e.dxf.center)) * scale
                r = e.dxf.radius * scale
                # Same entity/layer resolution as the PDF backend. The width is already paper mm.
                half = context.resolve_lineweight(e) / 2
                self.circles.append((e.dxf.handle, Point(c.x, c.y), r, half))
                outer = r + half
                bounds.append(box(c.x - outer, c.y - outer, c.x + outer, c.y + outer))
        self.tree = STRtree(shapes)
        self.rings = STRtree(bounds)

    @staticmethod
    def circle_gap(arrow, center, radius, half, target):
        # The distances attained on a filled triangle form a closed interval.
        # Use its exact radial range, never the polygonal chords of a rendered circle.
        vertices = [Vec2(p) for p in arrow.exterior.coords[:-1]]
        c = Vec2(center.x, center.y)
        near = arrow.distance(center)
        far = max(v.distance(c) for v in vertices)
        # Only absorb floating-point cancellation at the actual page coordinates.
        eps = 32 * ulp(max(abs(c.x), abs(c.y), radius, 1.0))
        if target and len(vertices) == 3 and abs(near - radius) <= eps:
            tip = min(range(3), key=lambda k: vertices[k - 1].distance(vertices[k - 2]))
            if abs(vertices[tip].distance(c) - radius) <= eps:
                return None
        gap = max(near - radius, radius - far, 0.0) - half
        return 0.0 if abs(gap) <= eps else gap

    def hits(self, tips, item):
        # For open curves keep the existing chord-error / normal-contact test.
        inner = tips.buffer(-0.001)
        hits = {
            self.edges[i].dxf.handle: None for i in self.tree.query(inner, predicate="intersects")
            if self.edges[i].dxftype() != "CIRCLE"
        }
        for i in self.rings.query(tips):
            handle, center, radius, half = self.circles[i]
            target = item["kind"] == "diameter" and item["edge_a"] == handle
            for arrow in getattr(tips, "geoms", (tips,)):
                gap = self.circle_gap(arrow, center, radius, half, target)
                if gap is not None and gap < 0:
                    hits[handle] = min(hits.get(handle, 0.0), gap)
        return hits

    def replacement_guard(self, prior, tips):
        # Existing open-curve hits may be reduced while resolving a crossing.
        # A printed-circle overlap never licenses a new obstructed route.
        limit = sum(value is None for value in self.hits(tips, prior).values())

        def accept(item, lines, arrows):
            hits = self.hits(arrows, item)
            return len(hits) <= limit and all(value is None for value in hits.values())

        return accept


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
        self.handles = []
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
                    self.handles.append(e.dxf.handle)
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
            if e.dxf.text.replace("—", "-") in ("A-A", "B-B", "C-C", "D-D", "E-E", "F-F", "G-G", "H-H", "K-K")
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

    def place(self, doc, spec, *, refine=False, previous=None, accept=None):
        item = self.plan(doc, spec, refine=refine, previous=previous, accept=accept)
        if item:
            item["dimension_handle"] = create(doc, item, self.scale).dxf.handle
        return item

    def plan(self, doc, spec, *, refine=False, previous=None, options=None, leaders=None, accept=None):
        """Reserve the best trial on this layout. Only place() or a complete chain commits it."""
        best = None
        scale = self.scale
        # Rendering into a disposable block uses the actual font, arrows and extension lines.
        low, high = self.rows.get(spec["view"], (45.5, 264.5))
        demand = self.demand.get((spec["view"], spec["kind"]), 0)
        bounds = self.limits[spec["view"]]
        if options is None:
            options = candidates(spec, doc, scale, bounds, demand, refine=refine)
        if previous is not None:
            lines, radial_indices, kinds = previous
            old = set(self.rulers.query(lines, predicate="crosses"))
            targets = old if radial_indices is None else old & radial_indices
            if not targets:
                return None
            protected = [
                ruling(kinds[j], self.ink[j]) for j in targets if j in kinds
                and not ruling(spec["kind"], lines).crosses(ruling(kinds[j], self.ink[j]))
            ]
            max_ink = len(self.lines.query(lines, predicate="crosses"))
            if radial_indices is None:
                foot = max((s.length for s in lines.geoms if s.bounds[3] - s.bounds[1] < 1e-7), default=0)
                options = self.routes(doc, spec, bounds, old, foot)
        for args, cost in options:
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
                if metric is not None and (refine or previous is not None or leaders is not None) and (
                    self.hits_arrow(*metric[2:]) or any(line.crosses(metric[2]) for line in leaders or ())
                ):
                    continue
                if (refine or previous is not None) and metric is not None:
                    crossed = set(self.rulers.query(metric[2], predicate="crosses"))
                    if previous is None:
                        if crossed:
                            continue
                    elif (not crossed <= old or targets <= crossed
                          or any(ruling(item["kind"], metric[2]).crosses(s) for s in protected)
                          or len(self.lines.query(metric[2], predicate="crosses")) > max_ink):
                        continue
                if metric is not None and accept and not accept(item, *metric[2:]):
                    continue
                if metric is not None and (best is None or metric[0] + cost < best[0]):
                    best = metric[0] + cost, item, metric
            finally:
                doc.modelspace().delete_entity(dim)
                doc.blocks.delete_block(block, safe=False)
        if best is None:
            return None
        _, item, metric = best
        self.remember(doc, item)
        self.reserve(metric)
        return {**item, "dimension_handle": None, "text_box_paper_mm": list(metric[1].bounds)}

    def hits_arrow(self, lines, arrows):
        # Include short strokes through a 4 mm arrow. Boundary contact alone is harmless.
        if not arrows.is_empty and len(self.rulers.query(arrows.buffer(-1e-6), predicate="intersects")):
            return True
        return any(
            self.ink[i].area and self.ink[i].buffer(-1e-6).intersects(lines)
            for i in self.rulers.query(lines, predicate="intersects")
        )

    def fork(self):
        """Trial reservations share immutable geometry, never the page's mutable lists."""
        trial = copy(self)
        trial.labels, trial.ink = self.labels.copy(), self.ink.copy()
        trial.spans = {k: spans.copy() for k, spans in self.spans.items()}
        return trial

    def rebuild(self, doc, fixed):
        trial = Layout(doc, self.scale, self.limits)
        trial.demand = self.demand
        leaders = []
        for item in fixed:
            shape = geometry(doc.entitydb[item["dimension_handle"]], self.scale)
            trial.remember(doc, item)
            trial.reserve((0, *shape))
            if item["kind"] in ("radius", "diameter"):
                leaders.append(shape[1])
        return trial, leaders

    def row(self, doc, chain, key, position, leaders, *, start=1):
        """Try the whole chain, with the same lettering, arrow, frame and cut clearances."""
        view, _, side = key
        points = [support(doc, spec)[0] for spec in chain]
        for pitch in (7, 6.5, 6, 5.5):
            trial, added = self.fork(), []
            for n, (spec, pts) in enumerate(zip(chain, points, strict=True), start):
                distance = position + n * pitch
                if any(1e-6 < abs(other - distance) < 5 for _, _, other in trial.spans.get(key, ())):
                    break
                opts = linear_candidates(spec, pts, self.scale, self.limits[view], lane=(side, side * distance))
                item = trial.plan(doc, spec, options=opts, leaders=leaders)
                if not item:
                    break
                added.append(item)
            else:
                return trial, added
        return None

    def flip_text(self, doc, item, leaders):
        axis = int(item["kind"] == "vertical")
        bounds = self.limits[item["view"]]
        at = item["paper_at_mm"]
        pos = at[1 - axis]
        side = -1 if pos < bounds[1 - axis] else 1
        opts = linear_candidates(item, support(doc, item)[0], self.scale, bounds, lane=(side, pos))
        options = (
            (a, cost) for a, cost in opts if a["text_at_mm"]
            and (a["text_at_mm"][axis] - at[axis]) * (item["text_at_mm"][axis] - at[axis]) < 0
        )
        return self.plan(doc, item, options=options, leaders=leaders)

    def open_lanes(self, doc, spec):
        bounds = self.limits[spec["view"]]
        for args, cost in candidates(spec, doc, self.scale, bounds, refine=True):
            rule = self.ruler(doc, spec | args)
            if rule and any(1e-6 < abs(d - rule[1][2]) < 5 for _, _, d in self.spans.get(rule[0], ())):
                continue
            yield args, cost

    def separate_rulers(self, doc, items):
        """Repair only actual intersections. Never sacrifice an existing dimension for clearance."""
        if len(items) < 2:
            return {}
        shapes = [geometry(doc.entitydb[d["dimension_handle"]], self.scale) for d in items]
        lines = [s[1] for s in shapes]
        pairs, arrows = linear_pairs(items, lines), arrow_pairs(shapes)
        visible = None
        for i, old in enumerate(items):
            if not pairs and not arrows:
                break
            crossed = any(i in pair for pair in pairs)
            obstructed = any(i in pair for pair in arrows)
            if not (crossed and old.get("text_at_mm") or obstructed) or old["kind"] == "angular":
                continue
            trial, leaders = self.rebuild(doc, items[:i] + items[i + 1:])
            if crossed and old.get("text_at_mm"):
                moved = trial.flip_text(doc, old, leaders)
            elif old["kind"] in ("horizontal", "vertical"):
                moved = trial.plan(doc, old, options=trial.open_lanes(doc, old), leaders=leaders)
            else:
                # A replacement leader must miss the ink of every other dimension.
                opts = trial.routes(doc, old, self.limits[old["view"]], set(), 0)
                visible = visible or VisibleInk(doc, self.scale)
                moved = trial.plan(doc, old, options=opts, leaders=lines[:i] + lines[i + 1:],
                                   accept=visible.replacement_guard(old, shapes[i][2]))
            if not moved:
                continue
            new_lines = trial.ink[-2]
            before = len(self.lines.query(lines[i], predicate="crosses"))
            if len(self.lines.query(new_lines, predicate="crosses")) > before:
                continue
            remaining = linear_pairs(items, lines[:i] + [new_lines] + lines[i + 1:])
            if not remaining.keys() <= pairs.keys() or (crossed and remaining.keys() == pairs.keys()):
                continue
            moved["dimension_handle"] = create(doc, moved, self.scale).dxf.handle
            verify(doc, moved)
            remove_dimension(doc, old)
            items[i], lines[i], pairs = moved, new_lines, remaining
            # plan() rejects any penetration in either direction against all fixed objects.
            arrows = {pair: pts for pair, pts in arrows.items() if i not in pair}
            self.ink, self.labels, self.spans = trial.ink, trial.labels, trial.spans
            self.refresh()
        return arrows

    def fit_chain(self, doc, items, chain):
        """Free a shared datum by moving outside text to the other end of its own ruler."""
        first = chain[0]
        view, axis = first["view"], int(first["kind"] == "vertical")
        datum = support(doc, first)[0][0][axis] * self.scale
        for old in items:
            if old["view"] != view or old["kind"] != first["kind"] or not old.get("text_at_mm"):
                continue
            box = old["text_box_paper_mm"]
            if not box[axis] <= datum <= box[axis + 2]:
                continue
            key, (_, _, position) = self.ruler(doc, old)
            base, leaders = self.rebuild(doc, [d for d in items if d is not old])
            moved = base.flip_text(doc, old, leaders)
            if not moved:
                continue
            # A disjoint short span may fit on the same line as the old dimension.
            for start in (0, 1):
                result = base.row(doc, chain, key, position, leaders, start=start)
                if result:
                    trial, added = result
                    trial.replace(doc, items, [old], [moved, *added])
                    return trial
        return None

    def replace(self, doc, items, removed, added):
        for item in added:
            item["dimension_handle"] = create(doc, item, self.scale).dxf.handle
            verify(doc, item)
        for old in removed:
            remove_dimension(doc, old)
            items.remove(old)
        items.extend(added)

    def locations(self, doc, items, key):
        group = []
        for d in items:
            if d["feature"].endswith((" 定位X", " 定位Y")) and (ruler := self.ruler(doc, d)) and ruler[0] == key:
                group.append((ruler[1][2], d))
        return [d for _, d in sorted(group, key=lambda pair: pair[0])]

    def insert_width(self, doc, items, width):
        """Give a short unplaced span the innermost lane. Restore every longer location."""
        view, axis = width["view"], int(width["kind"] == "vertical")
        for side in width["sides"]:
            key = view, axis, side
            group = self.locations(doc, items, key)
            if not group:
                continue
            position = self.ruler(doc, group[0])[1][2]
            base, leaders = self.rebuild(doc, [d for d in items if d not in group])
            result = base.row(doc, [width, *group], key, position, leaders, start=0)
            if result:
                trial, added = result
                trial.replace(doc, items, group, added)
                return trial
        return None

    def separate_counterbores(self, doc, items):
        """Try outward labels for paired recesses only if adjacent callouts cut through arrows."""
        group = [d for d in items if d.get("counterbore") and d["kind"] == "horizontal"]
        if not group or not self.arrow_clash(doc, group, items):
            return
        trial, leaders = self.rebuild(doc, [d for d in items if d not in group])
        added = []
        for spec in group:
            bounds = self.limits[spec["view"]]
            mid = (bounds[0] + bounds[2]) / 2
            opts = candidates(spec, doc, self.scale, bounds)
            outward = (
                (a, cost) for a, cost in opts if not a["text_at_mm"]
                or (a["text_at_mm"][0] - a["paper_at_mm"][0]) * (a["paper_at_mm"][0] - mid) > 0
            )
            item = trial.plan(doc, spec, options=outward, leaders=leaders)
            if not item:
                return
            added.append(item)
        self.replace(doc, items, group, added)

    def separate_width(self, doc, items, width):
        key, (_, _, position) = self.ruler(doc, width)
        group = self.locations(doc, items, key)
        if not group or abs(self.ruler(doc, group[0])[1][2] - position) > 1e-6:
            return
        base, leaders = self.rebuild(doc, [d for d in items if d not in group])
        result = base.row(doc, group, key, position, leaders)
        if result:
            trial, added = result
            trial.replace(doc, items, group, added)

    def arrow_clash(self, doc, group, items):
        shapes = [geometry(doc.entitydb[d["dimension_handle"]], self.scale) for d in items]
        return any(items[i] in group or items[j] in group for i, j in arrow_pairs(shapes))

    def distribute(self, doc, items, group):
        """Pack a shared row on either side. Return any requests that need the parent view."""
        base, leaders = self.rebuild(doc, [d for d in items if d not in group])
        view = group[0]["view"]
        bounds = self.limits[view]
        perp = int(group[0]["kind"] == "horizontal")
        next_lane = {-1: bounds[perp] - 10, 1: bounds[perp + 2] + 10}
        added, blocked = [], []
        for spec in sorted(group, key=lambda d: d["expected_mm"]):
            points = support(doc, spec)[0]
            opts = (
                opt for side in spec["sides"]
                for opt in linear_candidates(spec, points, self.scale, bounds, lane=(side, next_lane[side]))
            )
            item = base.plan(doc, spec, options=opts, leaders=leaders)
            if item is None:
                blocked.append(spec)
                continue
            side = base.ruler(doc, item)[0][2]
            next_lane[side] += side * 7
            added.append(item)
        return added, blocked

    def routes(self, doc, spec, bounds, old, foot):
        # Shortlist rays on the original arc or an already verified equal member.
        # Only a fully rendered DIMENSION can be accepted by assess().
        primary = spec["edge_a"]
        group = spec.get("arc_handles") or spec.get("circle_handles") or []
        rays, choices = [], []
        value = support(doc, spec)[1]
        for handle in dict.fromkeys([primary, *group]):
            pts, actual = support(doc, {**spec, "edge_a": handle})
            if abs(actual - value) > 1e-8 or display_value(actual) != display_value(value):
                continue
            edge = doc.entitydb[handle]
            center = pts[0] * self.scale
            for args, cost in radial_candidates(pts, self.scale, bounds, edge, refine=True):
                end = Vec2(args["paper_at_mm"])
                tail = end + Vec2(foot if end.x > center.x else -foot, 0)
                radius = edge.dxf.radius * self.scale
                arrow = 4 - radius if args["center_side"] else radius + 4
                rays.append([center + (end - center).normalize(arrow), end, tail])
                choices.append(({**args, "edge_a": handle}, cost + (handle != primary)))
        if not rays:
            return
        rays = linestrings(rays)
        blocked = set(self.notes.query(rays, predicate="intersects")[0])
        hits = {}
        for i, j in self.rulers.query(rays, predicate="crosses").T:
            if j not in old:
                blocked.add(i)
            else:
                hits.setdefault(i, set()).add(j)
        possible = (i for i in range(len(choices)) if i not in blocked and (not old or hits.get(i, set()) != old))
        for i in sorted(possible, key=lambda i: (len(hits.get(i, ())), choices[i][1]))[:160]:
            yield choices[i]

    def clear_radial_tips(self, doc, items):
        """Rotate on the same true circle/arc or a verified equal before other fallbacks."""
        def crossed(item, lines):
            # Flattened chords can falsely report the intended endpoint on a circle.
            return sum(self.handles[k] != item["edge_a"] for k in self.lines.query(lines, predicate="crosses"))

        visible = None
        for i, old in enumerate(items):
            if old["kind"] not in ("radius", "diameter") or doc.entitydb[old["edge_a"]].dxf.layer != "OUTLINE":
                continue
            visible = visible or VisibleInk(doc, self.scale)
            _, lines, tips = geometry(doc.entitydb[old["dimension_handle"]], self.scale)
            if not visible.hits(tips, old):
                continue
            trial, _ = self.rebuild(doc, items[:i] + items[i + 1:])
            before = crossed(old, lines)

            def clear(item, ink, arrows, model=visible, budget=before):
                return not model.hits(arrows, item) and crossed(item, ink) <= budget

            opts = trial.routes(doc, old, self.limits[old["view"]], set(), 0)
            moved = trial.plan(doc, old, options=opts, refine=True, accept=clear)
            if moved:
                moved["dimension_handle"] = create(doc, moved, self.scale).dxf.handle
                verify(doc, moved)
                remove_dimension(doc, old)
                items[i] = moved
                self.ink, self.labels, self.spans = trial.ink, trial.labels, trial.spans
                self.refresh()

    def check_saved(self, doc, items):
        """Read actual dimension blocks. A soft layout penalty is not a clearance check."""
        shapes = []
        for item in items:
            dim = doc.entitydb[item["dimension_handle"]]
            self.remember(doc, {**item, "paper_at_mm": Vec2(dim.dxf.defpoint) * self.scale})
            metric = self.assess(dim)
            if metric is None:
                raise ValueError(f"重新打开 DXF 后发现尺寸冲突 {item['dimension_handle']}。")
            self.reserve(metric)
            shapes.append(metric[1:])
        lines = [s[1] for s in shapes]
        visible = VisibleInk(doc, self.scale) if items else None
        return leader_crossings(items, lines) + [
            crossing(items, pair, sorted(points), "linear")
            for pair, points in sorted(linear_pairs(items, lines).items())
        ] + [
            crossing(items, pair, sorted(points), "arrow")
            for pair, points in sorted(arrow_pairs(shapes).items())
        ] + [
            {**crossing(items, (i,), [], "outline"), "outlines": [handle],
             **({"circle_gap_mm": gap} if gap is not None else {})}
            for i, (_, _, tips) in enumerate(shapes)
            for handle, gap in sorted(visible.hits(tips, items[i]).items())
        ]


def arrow_pairs(shapes):
    """One pair per two DIMENSION objects. Keep hits inside the actual arrow solids."""
    pairs = {}
    for kind in (1, 2):
        tree = STRtree([s[kind] for s in shapes])
        for i, (_, _, tips) in enumerate(shapes):
            inside = tips.buffer(-1e-6)
            for j in tree.query(inside, predicate="intersects"):
                if i == j or (kind == 2 and j < i):
                    continue
                overlap = inside.intersection(shapes[j][kind])
                for part in getattr(overlap, "geoms", [overlap]):
                    pt = part.representative_point()
                    pairs.setdefault(tuple(sorted((i, int(j)))), set()).add((pt.x, pt.y))
    return pairs


def ruling(kind, lines):
    """A change from an extension-only hit to a hit on the ruler is a new conflict."""
    if kind not in ("horizontal", "vertical"):
        return lines
    fixed = int(kind == "horizontal")
    return MultiLineString([
        s for s in getattr(lines, "geoms", [lines])
        if abs(s.bounds[fixed] - s.bounds[fixed + 2]) < 1e-6
    ])


def linear_pairs(items, lines):
    """Use the rendered dimension lines, including outside tails. Ignore extension lines."""
    owners, segments = [], []
    for i, (item, shape) in enumerate(zip(items, lines, strict=True)):
        if item["kind"] in ("horizontal", "vertical"):
            for segment in ruling(item["kind"], shape).geoms:
                owners.append(i)
                segments.append(segment)
    pairs = {}
    if segments:
        for a, b in STRtree(segments).query(segments, predicate="crosses").T:
            i, j = owners[a], owners[b]
            if i >= j or items[i]["kind"] == items[j]["kind"]:
                continue
            p = segments[a].intersection(segments[b])
            if min(p.distance(s.boundary) for s in (segments[a], segments[b])) > 1e-6:
                pairs.setdefault((i, j), set()).add((p.x, p.y))
    return pairs


def leader_pairs(items, lines):
    """Exclude shared endpoints and linear/linear pairs."""
    tree = STRtree(lines)
    pairs = {
        tuple(sorted((i, int(j)))) for i, item in enumerate(items) if item["kind"] in ("radius", "diameter")
        for j in tree.query(lines[i], predicate="crosses") if i != j
    }
    return sorted(pairs)


def crossing(items, pair, points, kind):
    return {
        "kind": kind,
        "handles": [items[k]["dimension_handle"] for k in pair],
        "features": [items[k]["feature"] for k in pair],
        "displayed": [items[k]["displayed"] for k in pair],
        "points_paper_mm": [list(p) for p in points],
    }


def leader_crossings(items, lines):
    hits = []
    for i, j in leader_pairs(items, lines):
        points = lines[i].intersection(lines[j])
        xy = [(pt.x, pt.y) for pt in getattr(points, "geoms", [points])]
        hits.append(crossing(items, (i, j), xy, "leader"))
    return hits


def remove_dimension(doc, item):
    dim = doc.entitydb[item["dimension_handle"]]
    block = dim.dxf.geometry
    doc.modelspace().delete_entity(dim)
    doc.blocks.delete_block(block, safe=False)


def reroute_leaders(doc, layout, items, *, transfer=None):
    """Accept only a strict subset of the original crossings within the same dimension group."""
    shapes = [geometry(doc.entitydb[d["dimension_handle"]], layout.scale) for d in items]
    pairs = leader_pairs(items, [shape[1] for shape in shapes])
    if not pairs:
        return
    if transfer:
        # A long location line can cut across a fan of leaders. Try one
        # verified transfer before moving the remaining rulers and leaders.
        counts = Counter(i for pair in pairs for i in pair if items[i]["kind"] in ("horizontal", "vertical"))
        for i, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])):
            if count >= 2 and transfer(items[i]):
                remove_dimension(doc, items.pop(i))
                shapes.pop(i)
                pairs = leader_pairs(items, [shape[1] for shape in shapes])
                break
    targets = {n for pair in pairs for n in pair}
    radial = {i for i in targets if items[i]["kind"] in ("radius", "diameter")}
    linear, leaders = sorted(targets - radial), sorted(radial)
    order = linear + leaders if transfer else leaders + linear
    empty = Layout(doc, layout.scale, layout.limits)
    visible = VisibleInk(doc, layout.scale)
    for i in order:
        spec = items[i]
        if i not in radial and spec["kind"] not in ("horizontal", "vertical"):
            continue
        # Projected outlines, cut marks and view extents never move.
        trial = copy(empty)
        trial.labels, trial.ink, trial.spans = empty.labels.copy(), empty.ink.copy(), {}
        leaders, kinds = set(), {}
        for k, (text, lines, arrows) in enumerate(shapes):
            if k == i:
                continue
            kinds[len(trial.ink)] = items[k]["kind"]
            if k in radial:
                leaders.add(len(trial.ink))
            if i not in radial:
                trial.remember(doc, items[k])
            trial.labels.append(text)
            trial.ink.extend((lines, arrows))
        trial.refresh()
        prior = shapes[i][1], None if i in radial else leaders, kinds
        guard = visible.replacement_guard(spec, shapes[i][2]) if i in radial else None
        replacement = trial.place(doc, spec, previous=prior, accept=guard)
        if replacement:
            remove_dimension(doc, spec)
            items[i] = replacement
            shapes[i] = geometry(doc.entitydb[replacement["dimension_handle"]], layout.scale)
