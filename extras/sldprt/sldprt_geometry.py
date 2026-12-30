"""Independent OCCT read-back and rigid, two-sided B-rep comparison of converter outputs."""

import json
import math
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from ezdxf.math import Vec3
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.Bnd import Bnd_Box
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_EDGE, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mcp" / "cad-three-view" / "engine"))
from annotation import TOL
from machining import cylinders
from project_step import digest, read_step, shapes
from recognition import cylinder_ends, face_info

# Same numerical target as project_step.read_step, not a manufacturing tolerance.
INTEGRATION = 1e-10


def _bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return [*box.CornerMin().Coord(), *box.CornerMax().Coord()]


def _slots(faces):
    """Report only obround ends proven to share both tangent side walls."""
    planes, groups = {}, []
    for i, face, surf, _ in faces:
        if surf.GetType() == GeomAbs_Plane:
            for e in shapes(face, TopAbs_EDGE):
                planes.setdefault(hash(e), []).append((e, i))
    for i, face, surf, area in faces:
        if surf.GetType() != GeomAbs_Cylinder or face.Orientation() != TopAbs_REVERSED:
            continue
        a, b = cylinder_ends(surf)
        d = 2 * surf.Cylinder().Radius()
        if a.distance(b) <= TOL or 2 * area > math.pi * d * a.distance(b) * (1 + INTEGRATION):
            continue
        # A periodic seam may split either half cylinder. Match true axis ends,
        # not face count or rounded coordinates.
        for p, q, width, members in groups:
            if abs(width - d) <= TOL and _pair_error(a, b, p, q) <= TOL:
                members.append(i)
                break
        else:
            groups.append((a, b, d, [i]))
    ends = []
    for a, b, d, members in groups:
        area = math.fsum(faces[i][3] for i in members)
        if not math.isclose(2 * area, math.pi * d * a.distance(b), rel_tol=INTEGRATION):
            continue
        sides = set()
        for i in members:
            for edge in shapes(faces[i][1], TopAbs_EDGE):
                for other, j in planes.get(hash(edge), ()):
                    plane = faces[j][2].Plane()
                    if edge.IsSame(other) and all(abs(plane.Distance(gp_Pnt(*p)) - d / 2) <= TOL for p in (a, b)):
                        sides.add(j)
        if len(sides) == 2:
            ends.append((members, a, b, d, sides))
    for (i, a, b, d, sides), (j, p, q, width, other) in combinations(ends, 2):
        if sides != other or abs(d - width) > TOL:
            continue
        v, w = a.lerp(b), p.lerp(q)
        span = w - v
        if span.magnitude <= TOL or abs(span.dot((a - b).normalize())) > TOL:
            continue
        if _pair_error(a + span, b + span, p, q) <= TOL:
            yield dict(faces=[*i, *j, *sorted(sides)], centers_mm=[list(v), list(w)],
                       width_mm=d, length_mm=d + span.magnitude, axial_span_mm=a.distance(b))


def _measure(body, volume):
    faces = list(face_info(body))
    mass, area = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(body, mass, INTEGRATION, True, False)
    surface_error = BRepGProp.SurfaceProperties_s(body, area, INTEGRATION)
    inertia = mass.PrincipalProperties()
    axes = [inertia.FirstAxisOfInertia(), inertia.SecondAxisOfInertia(), inertia.ThirdAxisOfInertia()]
    walls = []
    for i, face, surf, _ in faces:
        if surf.GetType() == GeomAbs_Plane:
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(face, props, INTEGRATION)
            normal = surf.Plane().Axis().Direction()
            if face.Orientation() == TopAbs_REVERSED:
                normal.Reverse()
            walls.append(dict(face=i, normal=list(normal.Coord()), center_mm=list(props.CentreOfMass().Coord()),
                              area_mm2=props.Mass()))

    def bands(inward):
        return [dict(faces=c.faces, diameter_mm=c.diameter, axis_ends_mm=[list(c.start), list(c.end)],
                     axial_span_mm=c.start.distance(c.end)) for c in cylinders(faces, inward=inward)]

    return dict(**volume, bbox_mm=_bounds(body), faces=len(faces), area_mm2=area.Mass(),
                center_mm=list(mass.CentreOfMass().Coord()), planes=walls,
                estimated_relative_area_error=surface_error,
                inertia_axes=[list(v.Coord()) for _, v in sorted(zip(inertia.Moments(), axes), key=lambda x: x[0])],
                cylinder_radii_mm=[s.Cylinder().Radius() for _, _, s, _ in faces if s.GetType() == GeomAbs_Cylinder],
                surfaces=dict(Counter(s.GetType().name.removeprefix("GeomAbs_") for _, _, s, _ in faces)),
                full_bores=bands(True), outer_cylinders=bands(False), rounded_slots=list(_slots(faces)))


def _read(path):
    report = dict(accepted=False, valid=False, solids=0, volume_mm3=None, warnings=[])
    try:
        path = Path(path)
        report["sha256"] = digest(path)
        shape, units, volumes = read_step(path)
        if digest(path) != report["sha256"]:
            raise ValueError("回读期间 STEP 发生变化。")
        solids = shapes(shape, TopAbs_SOLID)
        report.update(units=units, model_units="mm", solids=len(solids))
        if set(units) != {"millimetre"}:
            raise ValueError("离线转换器应输出毫米 STEP，请复核单位。")
        if TopExp_Explorer(shape, TopAbs_VERTEX, TopAbs_SOLID).More():
            raise ValueError("STEP 含独立于实体的几何，无法确认转换完整性。")
        bodies = [_measure(s, v) for s, v in zip(solids, volumes, strict=True)]
        report.update(bodies=bodies, bbox_mm=_bounds(shape), faces=sum(b["faces"] for b in bodies),
                      cylinder_radii_mm=[r for b in bodies for r in b["cylinder_radii_mm"]],
                      area_mm2=math.fsum(b["area_mm2"] for b in bodies))
        try:
            json.dumps(report, allow_nan=False)
        except ValueError:
            report = {k: report[k] for k in ("accepted", "valid", "sha256", "solids", "volume_mm3", "warnings")}
            raise ValueError("实体测量值存在非有限数。") from None
        for a, b in combinations(solids, 2):
            distance = BRepExtrema_DistShapeShape(a, b)
            if not distance.IsDone() or distance.InnerSolution() or not distance.Value() > TOL:
                raise ValueError("多实体相交、接触或无法核实间隙，不能直接汇总体积。")
        report["volume_mm3"] = math.fsum(b["volume_mm3"] for b in bodies)
        report.update(valid=True, accepted=True)
        return report, solids
    except Exception as exc:
        report["warnings"].append("STEP 实体回读失败，" + str(exc)[:300])
        return report, []


def inspect_step(path: Path) -> dict:
    """A valid single read-back is not proof of agreement between converters."""
    return _read(path)[0]


def _pair_error(a, b, c, d):
    return min(max(math.dist(a, i), math.dist(b, j)) for i, j in ((c, d), (d, c)))


def _centroid(report):
    return sum((Vec3(b["center_mm"]) * b["volume_mm3"] for b in report["bodies"]), Vec3()) / report["volume_mm3"]


def _alignments(left, right):
    """Map all right bodies together. Only direct frames, never scaling or reflection."""
    yield gp_Trsf()
    a, b = _centroid(left), _centroid(right)
    if a.distance(b) > TOL:
        tr = gp_Trsf()
        tr.SetTranslation(gp_Vec(*(a - b)))
        yield tr

    # Recover a roll about a symmetry axis when the part has no pair of
    # transverse planes (e.g. an elliptic extrusion). The frames only propose
    # transforms. All dimensions, positions and Booleans are checked below.
    def axes(report):
        return max(report["bodies"], key=lambda body: body["volume_mm3"])["inertia_axes"]

    x, y, _ = axes(right)
    frame_b = gp_Ax3(gp_Pnt(*b), gp_Dir(*x), gp_Dir(*y))
    x, y, _ = axes(left)
    for u in (Vec3(x), -Vec3(x)):
        for v in (Vec3(y), -Vec3(y)):
            tr = gp_Trsf()
            tr.SetDisplacement(frame_b, gp_Ax3(gp_Pnt(*a), gp_Dir(*u), gp_Dir(*v)))
            yield tr

    def planes(report):
        return sorted((p for body in report["bodies"] for p in body["planes"]),
                      key=lambda p: -p["area_mm2"])

    def frame(origin, p, q):
        axis = gp_Dir(*p["normal"])
        if q is None:
            return gp_Ax3(gp_Pnt(*origin), axis)
        return gp_Ax3(gp_Pnt(*origin), axis, gp_Dir(*q["normal"]))

    source, target = planes(right), planes(left)
    if not source or not target:
        return
    p = source[0]
    z = Vec3(p["normal"])
    q = next((w for w in source if z.cross(w["normal"]).magnitude > 0.1), None)

    def candidates(w):
        return [v for v in target if math.isclose(v["area_mm2"], w["area_mm2"], rel_tol=INTEGRATION)]

    first = frame(b, p, q)
    for u in candidates(p):
        for v in candidates(q) if q else (None,):
            if q and abs(z.dot(q["normal"]) - Vec3(u["normal"]).dot(v["normal"])) > TOL:
                continue
            tr = gp_Trsf()
            tr.SetDisplacement(first, frame(a, u, v))
            if not tr.IsNegative() and abs(tr.ScaleFactor() - 1) < 1e-14:
                yield tr


def _cut_empty(a, b):
    # Reuse the read-back bodies without letting one Boolean edit the next input.
    left, right = List_TopoDS_Shape(), List_TopoDS_Shape()
    left.Append(a)
    right.Append(b)
    cut = BRepAlgoAPI_Cut()
    cut.SetArguments(left)
    cut.SetTools(right)
    cut.SetNonDestructive(True)
    cut.Build()
    if not cut.IsDone() or cut.Shape().IsNull():
        raise ValueError("实体差集计算失败。")
    return cut.Shape().ShapeType() == TopAbs_COMPOUND and not TopoDS_Iterator(cut.Shape()).More()


def _match_features(x, y, tr):
    def point(p):
        return gp_Pnt(*p).Transformed(tr).Coord()

    def planes():
        # Include straight-sided slots and pockets, even when they are not
        # identified as a named feature. Compare each trimmed wall separately.
        available = list(y["planes"])
        errors = []
        if len(available) != len(x["planes"]):
            raise ValueError("平面壁数量不一致。")
        for p in x["planes"]:
            def error(q):
                normal = gp_Dir(*q["normal"]).Transformed(tr).Coord()
                return max(math.dist(p["center_mm"], point(q["center_mm"])),
                           math.dist(p["normal"], normal) * math.sqrt(p["area_mm2"]))

            q = min(available, key=error)
            delta = error(q)
            if delta > TOL or not math.isclose(p["area_mm2"], q["area_mm2"], rel_tol=INTEGRATION):
                raise ValueError("平面壁的位置、法向或面积不一致。")
            available.remove(q)
            errors.append(delta)
        return {"count": len(errors), "max_delta_mm": max(errors, default=0)}

    def compare(key, ends, dimensions):
        unmatched = list(y[key])
        errors = []
        for record in x[key]:
            if not unmatched:
                raise ValueError(key + " 数量不一致。")
            def error(other):
                points = _pair_error(*record[ends], *(point(p) for p in other[ends]))
                return max(points, *(abs(record[k] - other[k]) for k in dimensions))
            nearest = min(unmatched, key=error)
            errors.append(error(nearest))
            unmatched.remove(nearest)
        if unmatched or max(errors, default=0) > TOL:
            raise ValueError(key + " 特征位置、尺寸或数量不一致。")
        return {"count": len(errors), "max_delta_mm": max(errors, default=0)}

    return {key: compare(key, "axis_ends_mm", ("diameter_mm", "axial_span_mm"))
            for key in ("full_bores", "outer_cylinders")} | {
        "planes": planes(),
        "rounded_slots": compare("rounded_slots", "centers_mm", ("width_mm", "length_mm", "axial_span_mm"))}


def _verify(left, right, a, b, tr):
    available = set(range(len(b)))
    matches = []
    for i, x in enumerate(left["bodies"]):
        def error(j):
            y = right["bodies"][j]
            return math.dist(x["center_mm"], gp_Pnt(*y["center_mm"]).Transformed(tr).Coord())

        j = min(available, key=lambda j: (
            not math.isclose(x["volume_mm3"], right["bodies"][j]["volume_mm3"], rel_tol=INTEGRATION), error(j)))
        y = right["bodies"][j]
        available.remove(j)
        if error(j) > TOL:
            raise ValueError("实体重心偏差超限。")
        for key in ("volume_mm3", "area_mm2"):
            if not math.isclose(x[key], y[key], rel_tol=INTEGRATION):
                raise ValueError("逐实体 " + key + " 不一致。")
        aligned = b[j].Moved(TopLoc_Location(tr))
        bounds = _bounds(aligned)
        delta = max(abs(m - n) for m, n in zip(x["bbox_mm"], bounds, strict=True))
        if delta > TOL:
            raise ValueError("刚体对齐后实体范围不一致。")
        features = _match_features(x, y, tr)
        if not _cut_empty(a[i], aligned) or not _cut_empty(aligned, a[i]):
            raise ValueError("双向差集非空，实体边界或孔槽不一致。")
        matches.append(dict(left=i, right=j, max_bbox_delta_mm=delta, center_delta_mm=error(j),
                            volume_delta_mm3=abs(x["volume_mm3"] - y["volume_mm3"]),
                            features=features, both_cuts_empty=True))
    return matches


def compare_steps(a: Path, b: Path) -> dict:
    left, s1 = _read(a)
    right, s2 = _read(b)
    warnings = left["warnings"] + right["warnings"]
    report = dict(accepted=False, left=left, right=right, warnings=warnings,
                  tolerance_mm=TOL, integration_relative_target=INTEGRATION)
    if warnings:
        return report
    delta = abs(left["volume_mm3"] - right["volume_mm3"])
    report.update(volume_delta_mm3=delta, volume_relative_delta=delta / left["volume_mm3"],
                  unaligned_bbox_delta_mm=[abs(x - y) for x, y in zip(left["bbox_mm"], right["bbox_mm"])],
                  area_delta_mm2=abs(left["area_mm2"] - right["area_mm2"]))
    if left["solids"] != right["solids"]:
        warnings.append("两路转换实体数不一致。")
    if report["volume_relative_delta"] > INTEGRATION:
        warnings.append(f"两路转换体积相差 {delta:.9g} mm³，超过积分核查目标。")
    if not math.isclose(left["area_mm2"], right["area_mm2"], rel_tol=INTEGRATION):
        warnings.append("两路转换表面积不一致。")
    for side, data in (("left", left), ("right", right)):
        for i, body in enumerate(data["bodies"]):
            if any(not 0 <= body[k] <= INTEGRATION
                   for k in ("estimated_relative_integration_error", "estimated_relative_area_error")):
                warnings.append(f"{side} 实体 {i} 的体积或面积积分未达到核查目标。")
    if warnings:
        return report
    first_error = None
    try:
        for index, tr in enumerate(_alignments(left, right)):
            if index >= 128:
                break
            try:
                pairs = _verify(left, right, s1, s2, tr)
            except ValueError as exc:
                first_error = first_error or str(exc)
                continue
            report.update(accepted=True, pairs=pairs, right_to_left_mm=[
                [tr.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
            if index:
                warnings.append("已按同一直接刚体变换核对全部实体，请复核两路模型坐标系。")
            return report
    except Exception as exc:
        first_error = str(exc)[:300]
    warnings.append("无法确认无镜像刚体对齐及实体一致性，" + (first_error or "核查证据不足。"))
    return report
