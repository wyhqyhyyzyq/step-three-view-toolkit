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
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, GeomAbs_Torus
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopoDS import TopoDS
from project_step import projected_curves, shapes, view_directions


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


def visible_side(shape, front, right, holes):
    # Keep the primary plane fixed. Reversing the right direction swaps the two
    # adjacent viewing sides while retaining a consistent first-angle triad.
    lateral = [
        axis.dot(n) for axis, _ in holes for n in (front.cross(right), -right) if abs(axis.dot(n)) > 1 - 1e-9
    ]
    reversed_side = False
    if lateral and min(lateral) > 0:

        def exposes_circle(direction):
            views = view_directions(front, direction)
            return any(
                c["type"] == "circle"
                for side in ("top", "left")
                for c in projected_curves(shape, *views[side])["visible"]
            )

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


def choose_views(faces, records, request, path, shape):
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
    # If all verified bores share a direction missed by all three views,
    # use their actual inward cylinder normal. No extra HLR pass is needed.
    if holes and all(abs(n.dot(holes[0][0])) > 1 - 1e-9 for n, _ in holes):
        bore, params = holes[0]
        if all(abs(bore.dot(a)) < 1 - 1e-9 for a in (front, right, front.cross(right))):
            for i, face, s, _ in faces:
                if s.GetType() != GeomAbs_Cylinder or face.Orientation() != TopAbs_REVERSED:
                    continue
                cyl = s.Cylinder()
                n = Vec3(cyl.Axis().Direction().Coord())
                if (
                    abs(n.dot(bore)) < 1 - 1e-9
                    or abs(cyl.Radius() * 2 - params["diameter"]) > 0.000005 + 1e-9
                    or (Vec3(cyl.Location().Coord()) - Vec3(params["location"])).cross(n).magnitude > 1e-6
                ):
                    continue
                n = -n if n.dot(bore) > 0 else n
                x = right - n * right.dot(n)
                if x.magnitude > 1e-6:
                    return view_directions(n, x), {"method": "verified bore axis", "cylinder_face": i}
    right = (right - front * right.dot(front)).normalize()
    right, reversed_side = visible_side(shape, front, right, holes)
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
