"""Additional sections through rectangular recesses and intersecting bores."""

from annotation import TOL
from cut_regions import plane_regions
from ezdxf.math import Vec2, Vec3
from machining import diameter
from section_choice import Cut, pair_in_section
from section_visibility import prove_bore
from sections import centerline, depth_label

AXES = (Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1))


def rectangular_pockets(records):
    for row in records:
        if row["family"] != "pockets":
            continue
        p = row["parameters"]
        if (
            p.get("corner_radius")
            or p.get("end_radius")
            or p.get("edge_anchored")
            or not {
                "long_axis",
                "width_axis",
                "lo",
                "hi",
                "w_center",
                "d_lo",
                "d_hi",
                "width",
                "length",
                "depth",
            }
            <= p.keys()
        ):
            continue
        if {p["long_axis"], p["width_axis"]} not in ({"x", "y"}, {"x", "z"}, {"y", "z"}):
            continue
        i, j = ("xyz".index(p[k]) for k in ("long_axis", "width_axis"))
        k = 3 - i - j
        if abs(p["length"] - p["hi"] + p["lo"]) > TOL or abs(p["depth"] - p["d_hi"] + p["d_lo"]) > TOL:
            continue
        center = (
            AXES[i] * ((p["hi"] + p["lo"]) / 2)
            + AXES[j] * p["w_center"]
            + AXES[k] * ((p["d_hi"] + p["d_lo"]) / 2)
        )
        yield (
            row["id"],
            center,
            AXES[k],
            p["depth"],
            ((AXES[i], p["length"], "长"), (AXES[j], p["width"], "宽")),
        )


def pocket_walls(edges, o, x, y, pocket):
    _, center, depth_axis, depth, spans = pocket
    for j, (across, along) in enumerate(((x, y), (y, x))):
        if abs(along.dot(depth_axis)) < 1 - 1e-9 or abs((center - o).dot(x.cross(y))) > TOL:
            continue
        for axis, size, label in spans:
            if abs(axis.dot(across)) < 1 - 1e-9:
                continue
            mid = (center - o).dot(along)
            pair = pair_in_section(
                edges, j, (center - o).dot(across), size, (mid - depth / 2, mid + depth / 2)
            )
            if pair:
                return pair, j, size, label
    return None


def add_pocket_cuts(select, shape, main, extra, pockets):
    """Keep the main page fixed. A second cut must fit with the same parent view."""
    for pocket in pockets:
        _, center, depth_axis, _, _ = pocket
        for parent in list(select.views.values()):
            if not hasattr(parent, "geo") or (extra and extra[0].parent is not parent):
                continue
            geo = parent.geo
            z = Vec3(geo["normal_toward_viewer"])
            if abs(z.dot(depth_axis)) < 1 - 1e-9:
                continue
            size = (parent.hi - parent.lo).magnitude * 4
            for x, y in ((Vec3(geo["screen_right"]), z), (z, Vec3(geo["screen_up"]))):
                n = x.cross(y)
                if len(extra) >= 2 or any(
                    abs((center - c.origin).dot(n)) < TOL and abs(n.dot(c.x.cross(c.y))) > 1 - 1e-9
                    for c in [*main, *extra]
                ):
                    continue
                loops = plane_regions(shape, center, x, y, size)
                if not loops:
                    continue
                edges = [
                    ("", *seg[1:])
                    for region in loops
                    for ring in [region.rim, *region.voids]
                    for seg in ring.segments
                    if seg[0] == "line"
                ]
                if not pocket_walls(edges, center, x, y, pocket):
                    continue
                pts = [pt for region in loops for pt in region]
                height = max(p.y for p in pts) - min(p.y for p in pts)
                width = max(p.x for p in pts) - min(p.x for p in pts)
                if width > 143 / parent.scale or height > 135 / parent.scale:
                    continue
                extra.append(Cut(parent, center, x, y, loops, height=height * parent.scale, vertical=(x == z)))
    return extra


def mark_pockets(select, sec, o, x, y, pockets, marked, holes):
    for pocket in pockets:
        name, center, depth_axis, depth, _ = pocket
        proof = pocket_walls(sec.edges, o, x, y, pocket)
        if not proof:
            continue
        pair, j, size, label = proof
        if (name, label) in marked:
            continue
        side = (
            1
            if sum(p[1 - j] for p in pair[0][1:]) + 2 * sec.origin[1 - j] > sec.hi[1 - j] + sec.lo[1 - j]
            else -1
        )

        def anchor(edge, side=side, j=j):
            h, a, b = edge
            return h, "start" if side * (a[1 - j] - b[1 - j]) > 0 else "end"

        item = select.linear(
            sec,
            name + " 腔" + label,
            j,
            anchor(pair[0]),
            anchor(pair[1]),
            side,
            expected=size,
            sources=[name],
        )
        if item:
            item["sides"] = [side]
            # Leave a nearer lane for any narrower bore in this same direction.
            item["outer_lane"] = any(
                d.get("true_diameter")
                and d["view"] == sec.name
                and d["kind"] == item["kind"]
                and d["expected_mm"] < size
                for d in select.items
            )
        marked.add((name, label))
        if (name, "深") not in marked:
            # If the first side is busy, anchor the other side on the near
            # wall too. Avoid dragging a witness line across the recess.
            h, other = pair[0][0], pair[1][0]
            depth_dim = select.linear(
                sec, name + " 腔深", 1 - j, (h, "start"), (h, "end"), -1, expected=depth, sources=[name]
            )
            if depth_dim:
                depth_dim.update(sides=[-1], other_wall=other)
            marked.add((name, "深"))
        # A shared centre must be shown with a real axis. Otherwise require a location dimension.
        aligned = [
            r
            for r in holes
            if abs(depth_axis.dot(r["parameters"]["axis"])) > 1 - 1e-9
            and (center - Vec3(r["parameters"]["location"])).cross(depth_axis).magnitude < TOL
        ]
        if aligned:
            pt = sec.origin + Vec2((center - o).dot(x), (center - o).dot(y))
            direction = Vec2(1, 0) if j else Vec2(0, 1)
            if not any(
                e.dxf.layer == "CENTER"
                and abs(e.dxf.start[j] - pt[j]) < TOL
                and abs(e.dxf.end[j] - pt[j]) < TOL
                and min(e.dxf.start[1 - j], e.dxf.end[1 - j])
                < pt[1 - j]
                < max(e.dxf.start[1 - j], e.dxf.end[1 - j])
                for e in select.doc.modelspace().query("LINE")
            ):
                a = pt + direction * (sec.lo[1 - j] - pt[1 - j] - 2 / sec.scale)
                b = pt + direction * (sec.hi[1 - j] - pt[1 - j] + 2 / sec.scale)
                centerline(select, a, b)
        else:
            candidates = [
                (abs(p[1 - j] - pair[0][1][1 - j]), h, k)
                for h, a, b in sec.edges
                for p, k in ((a, "start"), (b, "end"))
                if abs(p[j] + sec.origin[j] - sec.lo[j]) < TOL
            ]
            if candidates:
                _, h, key = min(candidates)
                select.linear(
                    sec, name + " 腔" + label + "方向定位", j, (h, key), anchor(pair[0]), side, sources=[name]
                )
            else:
                select.gaps.append(name + " 腔" + label + "方向缺少定位基准")


def mark_cross_bores(select, sec, o, x, y, faces, pending, missing):
    """A cut chosen for a pocket can also cross another bore along its axis."""
    for row, original in [*missing]:
        name, p = row["id"], row["parameters"]
        if p.get("cbore") or p.get("csink") or p.get("spotface") or p["bottom"] not in ("flat", "through"):
            continue
        j = int(abs(x.dot(p["axis"])) > 1 - 1e-9)
        edges = [(h, Vec2(a.y, a.x), Vec2(b.y, b.x)) for h, a, b in sec.edges] if j else sec.edges
        proof = prove_bore(edges, faces, row, o, y if j else x, x if j else y)
        if not proof:
            continue
        evidence, (pair, face, wall) = proof
        if j:
            pair = [(h, Vec2(a.y, a.x), Vec2(b.y, b.x)) for h, a, b in pair]
        side = -1 if (x if j else y).dot(p["axis"]) > 0 else 1
        result = diameter(
            select, sec, pair, p["diameter"], name + " 孔径", side, [name], j, cylinder_face=face
        )
        if not result:
            continue
        if not any(b["hole"] == name for b in sec.evidence["bores"]):
            sec.evidence["bores"].append(evidence)
        mid = (Vec3(p["location"]) - o).dot(y if j else x)
        a, b = (Vec2(pt.x, mid) if j else Vec2(mid, pt.y) for pt in pair[0][1:])
        delta = (b - a).normalize(2 / sec.scale)
        centerline(select, sec.origin + a - delta, sec.origin + b + delta)
        if (
            p["bottom"] == "flat"
            and (not wall or wall["dimensioned_depth"])
            and not depth_label(select.doc, result, a.distance(b), False)
        ):
            h = pair[0][0]
            select.linear(
                sec, name + " 孔深", 1 - j, (h, "start"), (h, "end"), -1, expected=a.distance(b), sources=[name]
            )
        if wall:
            result["bore_wall_check"] = wall
            if not wall["dimensioned_depth"]:
                select.gaps.append(name + " 孔壁跨度与识别深度不一致，仅标直径")
        if original:
            pending.remove(original)
        else:
            select.gaps.append(name + " 断面已核孔径，孔口和孔轴定位需复核")
        missing.remove((row, original))


def annotate_recesses(select, sections, faces, holes, pockets, pending, unseen, marked):
    if not pockets:
        return
    missing = []
    for row in holes:
        spec = next((d for d in pending if d["sources"] == [row["id"]]), None)
        if spec or row["id"] in unseen:
            missing.append((row, spec))
    for evidence in sections:
        sec = select.views["section_" + evidence["id"][0]]
        o, x, y = (Vec3(evidence[k]) for k in ("origin_3d", "screen_right", "screen_up"))
        mark_pockets(select, sec, o, x, y, pockets, marked, holes)
        mark_cross_bores(select, sec, o, x, y, faces, pending, missing)
