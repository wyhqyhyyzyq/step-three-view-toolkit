"""Restricted placement fallback for otherwise obstructed concentric bore callouts."""

import math
from collections import defaultdict

import pymupdf
from annotation import TOL
from placement import VisibleInk, geometry, ruling
from shapely import STRtree


def visible_circle(edge):
    return edge.dxftype() == "CIRCLE" and edge.dxf.layer == "OUTLINE" and not edge.dxf.invisible


def blocked_groups(doc, scale, items, missing, other=()):
    """Require proof that every member has a full enclosing circle inside the 4 mm arrow."""
    eligible = defaultdict(list)
    covered = {s for d in [*items, *other] if d.get("true_diameter") for s in d.get("sources", [])}
    for d in items:
        ids = tuple(d.get("sources", ()))
        if (d["kind"] == "diameter" and d.get("unsectioned") and d.get("circle_handles")
                and ids and set(ids) <= missing - covered and len(ids) == len(d["circle_handles"])
                and d["feature"].split()[-1] in ("孔径", "沉孔直径")):
            eligible[d["view"], ids].append(d)
    if not eligible:
        return []
    circles = [e for e in doc.modelspace().query("CIRCLE") if visible_circle(e)]
    visible = VisibleInk(doc, scale)

    def blocked(handle):
        ring = doc.entitydb[handle]
        return visible_circle(ring) and any(
            TOL < e.dxf.radius - ring.dxf.radius < 4 / scale - TOL
            and ring.dxf.center.distance(e.dxf.center) <= TOL for e in circles
        )

    groups = []
    for group in eligible.values():
        if len(group) > 2 or len({d["feature"].split()[-1] for d in group}) != len(group):
            continue
        if not all(
            all(map(blocked, d["circle_handles"]))
            and visible.hits(geometry(doc.entitydb[d["dimension_handle"]], scale)[2], d) for d in group
        ):
            continue
        if len(group) == 2 and any(
            doc.entitydb[a].dxf.center.distance(doc.entitydb[b].dxf.center) > TOL
            for a, b in zip(*(d["circle_handles"] for d in group), strict=True)
        ):
            continue
        groups.append(group)
    return groups


def span_spec(item, group, kind):
    """Retain the radial source independently of the two new definition points."""
    h = item["edge_a"]
    i = item["circle_handles"].index(h)
    proof = {"circle": h, "role": item["feature"].split()[-1], "source": item["sources"][i]}
    for other in group:
        if other is not item:
            proof["companion"] = other["circle_handles"][i]
    start, end = ("west", "east") if kind == "horizontal" else ("south", "north")
    return dict(item, kind=kind, point_a=start, point_b=end, edge_b=h, circle_span=proof)


def plan_group(doc, layout, fixed, group):
    """Use different axes for both concentric dimensions. Do not partially replace a pair."""
    visible = VisibleInk(doc, layout.scale)
    base, leaders = layout.rebuild(doc, fixed)
    rules = [
        ruling(d["kind"], geometry(doc.entitydb[d["dimension_handle"]], layout.scale)[1])
        for d in fixed if d["kind"] in ("horizontal", "vertical")
    ]
    options = []
    for axes in (("horizontal", "vertical"), ("vertical", "horizontal")):
        trial = base.fork()
        added, score, spans = [], 0, rules.copy()
        for spec, kind in zip(group, axes, strict=False):
            candidate = span_spec(spec, group, kind)
            tree = STRtree(spans)

            def clear(item, lines, tips, occupied=tree):
                line = ruling(item["kind"], lines)
                return (not visible.hits(tips, item) and not len(occupied.query(line, predicate="intersects"))
                        and not len(visible.tree.query(line, predicate="intersects")))

            opts = trial.open_lanes(doc, candidate)
            item = trial.plan(doc, candidate, options=opts, leaders=leaders, accept=clear)
            if not item:
                break
            added.append(item)
            spans.append(ruling(kind, trial.ink[-2]))
            score += len(trial.lines.query(trial.ink[-2], predicate="crosses"))
        if len(added) == len(group):
            options.append((score, trial, added))
    return min(options, key=lambda x: x[0]) if options else None


def replace_group(doc, layout, items, group):
    attempt = plan_group(doc, layout, [d for d in items if d not in group], group)
    if not attempt:
        return False
    _, trial, added = attempt
    trial.replace(doc, items, group, added)
    layout.ink, layout.labels, layout.spans = trial.ink, trial.labels, trial.spans
    layout.refresh()
    return True


def rings(doc, group):
    return [
        tuple(sorted((doc.entitydb[a], doc.entitydb[b]), key=lambda e: e.dxf.radius))
        for a, b in zip(*(d["circle_handles"] for d in group), strict=True)
    ]


def minimum_gap(doc, scale, group):
    """Net gap on paper in mm after both half lineweights, not a model tolerance."""
    def width(edge):
        pen = edge.dxf.lineweight
        if pen < 0:
            pen = doc.layers.get(edge.dxf.layer).dxf.lineweight
        return pen / 100

    return min(
        scale * (outer.dxf.radius - inner.dxf.radius) - (width(inner) + width(outer)) / 2
        for inner, outer in rings(doc, group)
    )


def print_separated(pdf, doc, scale, group):
    """Inspect actual ink on four sectors of each ring pair. All lengths come from DXF."""
    if minimum_gap(doc, scale, group) <= 0:
        return False
    with pymupdf.open(pdf) as pages:
        pix = pages[0].get_pixmap(dpi=320, colorspace=pymupdf.csGRAY, alpha=False)
        height = pages[0].rect.height * 25.4 / 72
        for inner, outer in rings(doc, group):
            center = inner.dxf.center
            a, b = inner.dxf.radius, outer.dxf.radius

            def separated(angle, origin=center, lo=a, hi=b):
                radians = math.radians(angle)
                intensities = []
                for r in (lo, (lo + hi) / 2, hi):
                    x = scale * (origin.x + r * math.cos(radians))
                    y = height - scale * (origin.y + r * math.sin(radians))
                    intensities.append(pix.pixel(int(x * 320 / 25.4), int(y * 320 / 25.4))[0])
                return intensities[0] < 64 and intensities[1] > 200 and intensities[2] < 64

            for quadrant in range(0, 360, 90):
                if not any(separated(angle) for angle in range(quadrant + 10, quadrant + 85, 5)):
                    return False
    return True
