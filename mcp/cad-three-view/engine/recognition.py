"""Use separately installed local CLIs as advisers. Geometry and references stay in OCCT."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sysconfig
from importlib.metadata import version
from pathlib import Path

from ezdxf.math import Vec3
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, GeomAbs_Torus
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopoDS import TopoDS
from project_step import shapes, view_directions
from annotation import TOL

# Candidate windows for rounded CLI values only. Geometry, saved references
# and the agreement between distinct source faces still use TOL.
HINT_MM = 0.005 + TOL


def cylinder_ends(surface):
    cylinder = surface.Cylinder()
    start = Vec3(cylinder.Location().Coord())
    axis = Vec3(cylinder.Axis().Direction().Coord())
    return (start + axis * surface.FirstVParameter(), start + axis * surface.LastVParameter())


def full_cylinder_area(area, diameter, length):
    """A trimmed intersection may share the same V limits as a complete wall."""
    return length > TOL and math.isclose(area, math.pi * diameter * length, rel_tol=1e-7)


def planar_faces(row, faces):
    """Outward normals and bounded vertices of the named planes, in the STEP frame."""
    planes = []
    for i in row["faces"]:
        if not 0 <= i < len(faces):
            return []
        _, face, surface, _ = faces[i]
        if surface.GetType() != GeomAbs_Plane:
            return []
        normal = Vec3(surface.Plane().Axis().Direction().Coord())
        vertices = [Vec3(BRep_Tool.Pnt_s(TopoDS.Vertex(v)).Coord()) for v in shapes(face, TopAbs_VERTEX)]
        if not vertices:
            return []
        planes.append((-normal if face.Orientation() == TopAbs_REVERSED else normal, vertices))
    return planes


def support_point(shape, normal, reach):
    """Contact on the solid, independent of the HLR silhouette approximation."""
    plane = gp_Pln(gp_Pnt(*(normal * reach)), gp_Dir(*normal))
    face = BRepBuilderAPI_MakeFace(plane, -reach, reach, -reach, reach).Face()
    distance = BRepExtrema_DistShapeShape(shape, face, 1e-10)
    if distance.IsDone() and distance.NbSolution():
        return Vec3(distance.PointOnShape1(1).Coord())
    return None


def resolve_bore_diameters(records, faces):
    """Recover full-precision diameters and axial spans from the indicated OCCT faces.

    The bore diameter hint has five decimals, the depth only two. Resolve
    the seat first so the inner cylinder must start at the real shoulder.
    """
    for row in records:
        if row["family"] != "holes":
            continue
        p = row["parameters"]
        axis = Vec3(p["axis"])
        seat = p.get("cbore") or {}
        for feature, indices in ((seat, seat.get("faces")), (p, p.get("bore_faces"))):
            if not feature or not indices:
                continue
            values, spans = [], []
            entry = Vec3(p["location"])
            if feature is p and seat:
                entry += axis * seat["depth"]
            for i in indices:
                if not 0 <= i < len(faces):
                    break
                _, face, surface, _ = faces[i]
                if surface.GetType() != GeomAbs_Cylinder or face.Orientation() != TopAbs_REVERSED:
                    break
                cylinder = surface.Cylinder()
                if (
                    abs(axis.dot(cylinder.Axis().Direction().Coord())) < 1 - 1e-9
                    or (Vec3(cylinder.Location().Coord()) - Vec3(p["location"])).cross(axis).magnitude > TOL
                    or abs(2 * cylinder.Radius() - feature["diameter"]) > 0.000005 + 1e-10
                ):
                    break
                values.append(2 * cylinder.Radius())
                spans.append(sorted((point - entry).dot(axis) for point in cylinder_ends(surface)))
            else:
                if max(values) - min(values) <= TOL:
                    feature["diameter"] = values[0]
                    if feature is p:
                        direction = Vec3(cylinder.Axis().Direction().Coord())
                        row["_bore_axis"] = list(direction if axis.dot(direction) > 0 else -direction)
                    # A crossing can end on a curved surface. Its longest
                    # generator alone must not justify hiding both tangents.
                    depth = spans[0][1]
                    if (
                        TOL < abs(depth - feature["depth"]) <= HINT_MM
                        and all(abs(a) <= TOL and abs(b - depth) <= TOL for a, b in spans)
                        and full_cylinder_area(sum(faces[i][3] for i in set(indices)), values[0], depth)
                    ):
                        feature["depth_hint_mm"] = feature["depth"]
                        feature["depth"] = depth


def uncovered_levels(records, faces, axial):
    """A slot wall or counterbore shoulder may also be reported as a step."""
    by_face = set()
    for row in records:
        family = row["family"]
        if family in ("slots", "chamfers", "fillets") or (axial and family == "turned_bodies"):
            by_face.update(row.get("faces", []))
    seats = []
    for row in records:
        p = row["parameters"]
        if row["family"] == "holes" and p.get("cbore"):
            seats.append((p["cbore"].get("faces", []), p.get("bore_faces", [])))

    def shoulder(index):
        if not 0 <= index < len(faces) or faces[index][2].GetType() != GeomAbs_Plane:
            return False
        rim = list(shapes(faces[index][1], TopAbs_EDGE))
        if len(rim) != 2:
            return False

        def touches(ids):
            return any(edge.IsSame(other) for i in ids if 0 <= i < len(faces)
                       for other in shapes(faces[i][1], TopAbs_EDGE) for edge in rim)

        return any(touches(outer) and touches(inner) for outer, inner in seats)

    for row in records:
        if row["family"] in ("risers", "step_levels"):
            ids = row.get("faces", [])
            if not ids or not all(i in by_face or shoulder(i) for i in ids):
                yield row["id"] + " 台阶或凸台的轮廓、高度及定位需单独复核"


def advise(source: Path, sha: str, stage: Path):
    """Bind both outputs to this exact STEP. A foreign coordinate system is never an edge reference."""
    tools = {}
    for name, args in [
        ("quiddity", [source]),
        (
            "draftwright",
            [
                "plan",
                source,
                "--size",
                "A3",
                "--set",
                "sheet/projection=first",
                "--set",
                "views/iso/omit=true",
            ],
        ),
    ]:
        cli = Path(sysconfig.get_path("scripts")) / (name + (".exe" if os.name == "nt" else ""))
        if not cli.is_file():
            raise ValueError(f"缺少 {name}，请在当前 Python 环境执行 pip install -r requirements.txt。")
        try:
            proc = subprocess.run(
                [str(cli), *args],
                cwd=stage,
                capture_output=True,
                timeout=180 if name == "draftwright" else 90,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if proc.returncode:
                raise ValueError(proc.stderr.decode("utf-8", "replace")[-450:])
            result = json.loads(proc.stdout)
            data = result["document"] if name == "quiddity" else result
            binding = data if name == "quiddity" else data["binding"]
            if binding["source_sha256"] != sha:
                raise ValueError("源文件哈希不符")
            if name == "quiddity":
                if data["coordinate_space"] != "file" or not isinstance(data["records"], list):
                    raise ValueError("特征坐标系不适用")
            elif data["spec"]["sheet"]["projection"] != "first" or not isinstance(data["dimensions"], list):
                raise ValueError("方案投影法不符")
            tools[name] = {"version": version(name), "data": data}
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
            warning = (
                f"{name} 超时（{exc.timeout} 秒），请减少并行任务后单独重跑。"
                if isinstance(exc, subprocess.TimeoutExpired)
                else f"{name} 输出未通过核查，请检查 {name}.json。"
            )
            tools[name] = {"version": version(name), "error": str(exc)[:500], "warning": warning, "data": {}}
    return tools


def projected(view, pt):
    point = Vec3(pt)
    return point.dot(view["screen_right"]), point.dot(view["screen_up"])


def canonical(v):
    """Resolve the sign using the strongest global component, even for a rotated part."""
    v = Vec3(v).normalize()
    i = max(range(3), key=lambda j: round(abs(v[j]), 9))
    return -v if v[i] < 0 else v


def face_info(shape):
    for i, f in enumerate(shapes(shape, TopAbs_FACE)):
        face = TopoDS.Face(f)
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        yield i, face, BRepAdaptor_Surface(face), props.Mass()


def coaxial_view(cylinders, planes, faces, axes):
    if cylinders:
        v, origin, _, _ = max(cylinders, key=lambda c: c[3])
        if all(
            abs(v.dot(u)) > 1 - 1e-9 and v.cross(p - origin).magnitude < 1e-6 for u, p, _, _ in cylinders
        ) and all(abs(v.dot(n)) > 1 - 1e-9 for _, n, _ in planes):
            right = canonical(v)
            # Look from the smaller end to keep as many of the shoulders as possible visible.
            if planes:
                exposed = []
                for i, _, a in planes:
                    p = Vec3(faces[i][2].Plane().Location().Coord())
                    exposed.append((right.dot(p), a))
                if max(exposed)[1] < min(exposed)[1]:
                    right = -right
            target = min([-axes[1], axes[2], axes[0]], key=lambda a: abs(a.dot(right)))
            front = (target - right * target.dot(right)).normalize()
            return view_directions(front, right), {"method": "coaxial", "right": list(right)}
    return None


def visible_circle(curves_for, view, location, diameter):
    normal, right = map(Vec3, view)
    up = normal.cross(right)
    center = (location.dot(right), location.dot(up))
    return any(
        c["type"] == "circle" and abs(2 * c["radius"] - diameter) < TOL
        and math.dist(c["center"], center) < TOL
        for c in curves_for(*view)["visible"]
    )


def visible_bore(curves_for, view, holes):
    return any(
        abs(axis.dot(view[0])) >= 1 - 1e-9
        and visible_circle(curves_for, view, Vec3(p["location"]), p["diameter"])
        for axis, p in holes
    )


def exposed_boss_view(faces, records, front, right, holes, curves_for):
    """The largest plane may be the back of a plate. Keep every bore visible."""
    bosses = [r for r in records if r["family"] == "bosses"]
    if not bosses or any(Vec3(r["parameters"]["axis"]).distance(-front) > TOL for r in bosses):
        return None
    if any(
        axis.cross(front).magnitude > TOL or p["bottom"] != "through"
        or p.get("cbore") or p.get("spotface") or p.get("csink")
        for axis, p in holes
    ):
        return None
    from machining import cylinders, measured_boss, measured_slot

    bands = list(cylinders(faces))
    rims = []
    for row in bosses:
        measured = measured_boss(row, bands)
        if not measured:
            return None
        band, tip, _ = measured
        rims.append((tip, band.diameter))
    # A common slot axis can run horizontally without rotating the plate off its edges.
    slots = [measured_slot(r, faces) for r in records if r["family"] == "slots"]
    up = canonical(front.cross(right))
    if slots and all(
        r and (Vec3(r["parameters"]["end_hi"]) - Vec3(r["parameters"]["end_lo"])).cross(up).magnitude < TOL
        for r in slots
    ):
        right = up
    views = view_directions(-front, right)
    if all(visible_circle(curves_for, views["front"], *rim) for rim in rims) and all(
        visible_circle(curves_for, views["front"], Vec3(p["location"]), p["diameter"]) for _, p in holes
    ):
        return views, {"method": "verified boss end", "boss_faces": [r["faces"] for r in bosses]}
    return None


def visible_side(curves_for, front, right, holes):
    # Keep the primary plane fixed. Reversing the right direction swaps the two
    # adjacent viewing sides while retaining a consistent first-angle triad.
    lateral = [
        axis.dot(n) for axis, _ in holes for n in (front.cross(right), -right) if abs(axis.dot(n)) > 1 - 1e-9
    ]
    reversed_side = False
    if lateral and min(lateral) > 0:

        def exposes_circle(direction):
            views = view_directions(front, direction)
            return any(visible_bore(curves_for, views[side], holes) for side in ("top", "left"))

        if not exposes_circle(right) and exposes_circle(-right):
            right = -right
            reversed_side = True
    return right, reversed_side


def rank_planes(planes, holes):
    biggest = max(a for _, _, a in planes)
    candidates = []
    for i, n, area in planes:
        entrances = parallel = 0
        for axis, p in holes:
            dot = axis.dot(n)
            if abs(dot) > 1 - 1e-8:
                parallel += 1
                if dot < 0 and (p["bottom"] != "through" or p.get("cbore") or p.get("csink")):
                    entrances += 1
        score = area / biggest + min(parallel, 5) * 0.14 + min(entrances, 3) * 0.8
        candidates.append((round(score, 8), int(n.dot(canonical(n)) > 0), -i, n))
    return candidates


def choose_views(faces, records, request, path, curves_for):
    """Orient plates by real planar faces and edges; prefer entrances over the back of a blind bore."""
    if request.get("front") is not None:
        return view_directions(request["front"], request["right"]), {"method": "specified"}
    axes = [Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1)]
    if path and path["bends"]:
        n = canonical(path["bends"][0]["normal"])
        r = Vec3(path["ends"][0]["axis"])
        if abs(n.dot(r)) < 1e-7:
            return view_directions(n, canonical(r)), {"method": "bend plane", "normal": list(n)}
    planes, cylinders, lines = [], [], []
    for i, f, s, area in faces:
        if s.GetType() == GeomAbs_Cylinder:
            ax = s.Cylinder().Axis()
            cylinders.append(
                (Vec3(ax.Direction().Coord()), Vec3(ax.Location().Coord()), s.Cylinder().Radius(), area)
            )
        if s.GetType() != GeomAbs_Plane:
            continue
        normal = Vec3(s.Plane().Axis().Direction().Coord())
        if f.Orientation() == TopAbs_REVERSED:
            normal = -normal
        planes.append((i, normal, area))
        for edge in shapes(f, TopAbs_EDGE):
            c = BRepAdaptor_Curve(TopoDS.Edge(edge))
            if c.GetType() == GeomAbs_Line:
                lines.append(
                    (c.LastParameter() - c.FirstParameter(), canonical(c.Line().Direction().Coord()))
                )
    turned = coaxial_view(cylinders, planes, faces, axes)
    if turned:
        return turned
    if not planes:
        return view_directions((0, -1, 0), (1, 0, 0)), {"method": "default", "reason": "no planar face"}
    holes = [(Vec3(h["parameters"]["axis"]), h["parameters"]) for h in records if h["family"] == "holes"]
    candidates = rank_planes(planes, holes)
    _, _, idx, front = max(candidates)
    choices = [
        (round(length, 7), round(abs(v.x), 7), round(abs(v.y), 7), v)
        for length, v in lines
        if abs(v.dot(front)) < 1e-8
    ]
    right = max(choices, key=lambda x: x[:3])[-1] if choices else min(axes, key=lambda a: abs(front.dot(a)))
    # A round flange has no planar straight edge to orient the end view.
    # Use a row of the rectangular pattern, or a diameter through opposite
    # members of a bolt circle, so paired holes share the same cutting plane.
    if not choices:
        for row in records:
            if row.get("record_type") not in ("RectangularHoleSet", "BoltCircle"):
                continue
            group = row["parameters"]["holes"]
            if len(group) < 3 or any(Vec3(p["axis"]).cross(front).magnitude > 1e-6 for p in group):
                continue
            points = [Vec3(p["location"]) for p in group]
            edges = [p - points[0] for p in points[1:]]
            sign = 1 if len(group) == 4 else -1
            edge = min(edges, key=lambda e: (sign * round(e.magnitude, 6), -abs(e.x), -abs(e.y)))
            if edge.magnitude > 1e-6 and abs(edge.dot(front)) < 1e-6:
                right = canonical(edge.normalize())
                break
    right = (right - front * right.dot(front)).normalize()
    # An oblique plate can hide the true shape of every bore in all three
    # standard views. Only replace the face choice for a single proven axis
    # family and an independently visible circle at the right centre.
    bores = [h for h in records if h["family"] == "holes"]
    if bores and all("_bore_axis" in h for h in bores):
        normal = Vec3(bores[0]["_bore_axis"])
        aligned = any(abs(normal.dot(n)) > 1 - 1e-9 for n in (front, right, front.cross(right)))
        if not aligned and all(abs(normal.dot(h["_bore_axis"])) > 1 - 1e-9 for h in bores):
            horizontal = right if abs(normal.dot(right)) < 0.95 else front
            horizontal = (horizontal - normal * normal.dot(horizontal)).normalize()
            if normal.dot(front) < 0:
                normal = -normal
            for direction in (normal, -normal):
                views = view_directions(direction, horizontal)
                if visible_bore(curves_for, views["front"], holes):
                    return views, {"method": "verified bore axis", "normal": list(direction),
                                   "bore_faces": bores[0]["parameters"]["bore_faces"]}
    exposed = exposed_boss_view(faces, records, front, right, holes, curves_for)
    if exposed:
        return exposed
    right, reversed_side = visible_side(curves_for, front, right, holes)
    return view_directions(front, right), {
        "method": "face + axis + edge",
        "reversed_for_visible_side": reversed_side,
        "front_face": -idx,
        "candidate_scores": [{"face": -i, "score": s} for s, _, i, _ in sorted(candidates, reverse=True)[:8]],
    }


def volume_check(shape, volumes):
    """Reintegrate with a different accuracy target, retaining the actual difference."""
    for solid, record in zip(shapes(shape, TopAbs_SOLID), volumes, strict=True):
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid, props, 1e-7, True, False)
        v = record["volume_mm3"]
        record["check_mm3"] = props.Mass()
        record["delta_mm3"] = abs(props.Mass() - v)
        record["relative_delta"] = record["delta_mm3"] / v


def round_path(faces, volume):
    """Only accept one unbranched constant round section with planar ends.

    Independent checks: end areas, whole lateral area and sum of straight/torus lengths,
    plus volume divided by section area. Reject trims, partial cylinders and freeforms.
    """
    planes, walls, bends = [], [], []
    for i, _, s, a in faces:
        kind = s.GetType()
        u, v = s.LastUParameter() - s.FirstUParameter(), s.LastVParameter() - s.FirstVParameter()
        if kind == GeomAbs_Plane:
            planes.append((i, s, a))
        elif kind == GeomAbs_Cylinder and abs(u - math.tau) < 1e-7:
            cyl = s.Cylinder()
            base, d = Vec3(cyl.Location().Coord()), Vec3(cyl.Axis().Direction().Coord())
            walls.append(
                {
                    "face": i,
                    "radius": cyl.Radius(),
                    "length": v,
                    "area": a,
                    "ends": [list(base + d * t) for t in (s.FirstVParameter(), s.LastVParameter())],
                }
            )
        elif kind == GeomAbs_Torus and abs(v - math.tau) < 1e-7 and 0 < u < math.tau:
            tor = s.Torus()
            center = Vec3(tor.Location().Coord())
            normal = Vec3(tor.Axis().Direction().Coord())
            radius = tor.MajorRadius()
            ends = [
                list(center + (Vec3(s.Value(t, 0).Coord()) - center).normalize(radius))
                for t in (s.FirstUParameter(), s.LastUParameter())
            ]
            bends.append(
                {
                    "face": i,
                    "radius": tor.MinorRadius(),
                    "length": radius * u,
                    "area": a,
                    "bend_radius": radius,
                    "sweep_deg": math.degrees(u),
                    "center": list(center),
                    "normal": list(normal),
                    "ends": ends,
                }
            )
        else:
            return None
    if len(planes) != 2 or not walls or not bends:
        return None
    return verify_round_path(planes, walls + bends, volume)


def verify_round_path(planes, all_parts, volume):
    radii = sorted({round(r["radius"], 7) for r in all_parts})
    if len(radii) > 2:
        return None
    outer = max(r["radius"] for r in all_parts)
    inner = min(r["radius"] for r in all_parts) if len(radii) > 1 else 0.0
    area = math.pi * (outer**2 - inner**2)
    if any(not math.isclose(a, area, rel_tol=1e-7) for _, _, a in planes):
        return None
    segments = [r for r in all_parts if abs(r["radius"] - outer) < 1e-7]
    for s in all_parts:
        if not math.isclose(s["area"], s["length"] * math.tau * s["radius"], rel_tol=1e-7):
            return None
    ends = []
    pts = [Vec3(p) for part in segments for p in part["ends"]]
    for i, s, _ in planes:
        axis = Vec3(s.Plane().Axis().Direction().Coord())
        origin = Vec3(s.Plane().Location().Coord())
        choices = [
            p
            for p in pts
            if abs((p - origin).dot(axis)) < 1e-6 and sum(p.distance(q) < 1e-6 for q in pts) == 1
        ]
        if len(choices) != 1:
            return None
        ends.append({"face": i, "center": list(choices[0]), "axis": list(axis)})
    if ends[0]["center"] == ends[1]["center"]:
        return None
    pending, ordered = segments[:], []
    head = Vec3(ends[0]["center"])
    while pending:
        matches = [(s, j) for s in pending for j, p in enumerate(s["ends"]) if Vec3(p).distance(head) < 1e-6]
        if len(matches) != 1:
            return None
        s, j = matches[0]
        pending.remove(s)
        ordered.append({**s, "ends": s["ends"][:: 1 if j == 0 else -1]})
        head = Vec3(s["ends"][1 - j])
    length = sum(s["length"] for s in segments)
    if head.distance(ends[1]["center"]) > 1e-6 or not math.isclose(length, volume / area, rel_tol=1e-7):
        return None
    return {
        "ends": ends,
        "segments": ordered,
        "outer_diameter": outer * 2,
        "inner_diameter": inner * 2,
        "length_mm": length,
        "volume_over_area_mm": volume / area,
        "wall_mm": outer - inner if inner else None,
        "bends": [s for s in ordered if "bend_radius" in s],
        "end_center_distance_mm": Vec3(ends[0]["center"]).distance(ends[1]["center"]),
    }
