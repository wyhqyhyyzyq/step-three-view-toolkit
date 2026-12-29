"""Restricted placement fallback for otherwise obstructed concentric bore callouts."""

from collections import defaultdict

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
            and visible.hits(geometry(doc.entitydb[d["dimension_handle"]], scale)[2]) for d in group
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
                return (not visible.hits(tips) and not len(occupied.query(line, predicate="intersects"))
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
