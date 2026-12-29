"""GB/T 4459.1 conventions for verified, explicitly modelled external cylindrical threads."""

from collections import Counter
from math import atan2, isfinite, pi, tau

from annotation import TOL
from ezdxf.math import Vec2, Vec3
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import GeomAbs_BSplineCurve, GeomAbs_Circle, GeomAbs_Cylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FORWARD, TopAbs_SHELL
from OCP.TopoDS import TopoDS
from project_step import shapes
from section_visibility import uncovered

# Sampling uncertainty of the thread recognizer and its helical curves only.
SAMPLE_MM = 0.0015


def winding(curve, origin, axis, radius, lead):
    """Cross-check the helix on the source. Concentric steps and grooves have zero lead."""
    if curve.GetType() != GeomAbs_BSplineCurve:
        return 0
    lo, hi = curve.FirstParameter(), curve.LastParameter()
    n = min(512, max(32, curve.NbPoles()))
    prev = None
    angle = 0
    for i in range(n + 1):
        p = Vec3(curve.Value(lo + (hi - lo) * i / n).Coord()) - origin
        z = p.dot(axis)
        radial = p - axis * z
        if abs(radial.magnitude - radius) > SAMPLE_MM:
            return 0
        if prev is None:
            start = z
        else:
            angle += atan2(axis.dot(prev.cross(radial)), prev.dot(radial))
            if abs(z - start - lead * angle / tau) > SAMPLE_MM:
                return 0
        prev = radial
    if abs(angle) > 1e-5:
        return abs(angle / tau), start, z
    return None


def crest_radius(row, faces, origin, axis):
    """Use a sampled radius only to identify one coaxial set of external cylinders."""
    p = row["parameters"]
    indices = p.get("crest_faces")
    if not indices or not set(indices).issubset(row["faces"]):
        return None
    radii = []
    for i in indices:
        if not 0 <= i < len(faces):
            return None
        _, face, surface, _ = faces[i]
        if surface.GetType() != GeomAbs_Cylinder or face.Orientation() != TopAbs_FORWARD:
            return None
        cylinder = surface.Cylinder()
        if (
            (Vec3(cylinder.Location().Coord()) - origin).cross(axis).magnitude > TOL
            or axis.cross(cylinder.Axis().Direction().Coord()).magnitude > TOL
            or not abs(cylinder.Radius() - p["major_diameter"] / 2) <= SAMPLE_MM
        ):
            return None
        radii.append(cylinder.Radius())
    return radii[0] if max(radii) - min(radii) <= TOL else None


def envelope(row, faces):
    """Replace just the tooth faces between two complete, coaxial crest rings."""
    p = row["parameters"]
    axis = Vec3(p["axis"]["direction"]).normalize()
    origin = Vec3(p["axis"]["point"])
    crest, root = crest_radius(row, faces, origin, axis), p["minor_diameter"] / 2
    lead = p["pitch"] * p["starts"] * (-1 if p["hand"] == "left" else 1)
    if (
        p["side"] != "external"
        or p["hand"] not in ("left", "right")
        or crest is None
        or not 0 < root < crest
        or not p["end"] > p["start"]
        or abs(lead) <= TOL
    ):
        return None
    keys = ShapeMap()
    counts = Counter()
    for i in row["faces"]:
        _, face, _, _ = faces[i]
        counts.update(keys.Add(e) for e in shapes(face, TopAbs_EDGE))
    rings = {}
    turns = [0.0, 0.0]
    limits = []
    for idx, n in counts.items():
        c = BRepAdaptor_Curve(TopoDS.Edge(keys.FindKey(idx)))
        if n == 2:
            for j, radius in enumerate((crest, root)):
                sample = winding(c, origin, axis, radius, lead)
                if sample:
                    turns[j] += sample[0]
                    limits.extend(sample[1:])
            continue
        if n != 1 or c.GetType() != GeomAbs_Circle:
            return None
        circle = c.Circle()
        delta = Vec3(circle.Location().Coord()) - origin
        if (
            abs(circle.Radius() - crest) > TOL
            or delta.cross(axis).magnitude > TOL
            or Vec3(circle.Axis().Direction().Coord()).cross(axis).magnitude > TOL
        ):
            return None
        station = round(delta.dot(axis), 7)
        rings[station] = rings.get(station, 0) + c.LastParameter() - c.FirstParameter()
    if len(rings) != 2 or any(abs(a - tau) > TOL for a in rings.values()) or min(turns) < 2:
        return None
    lo, hi = sorted(rings)
    if lo > p["start"] + TOL or hi < p["end"] - TOL:
        return None
    if max(abs(min(limits) - p["start"]), abs(max(limits) - p["end"])) > SAMPLE_MM:
        return None
    base = origin + axis * lo
    side = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*base), gp_Dir(*axis)), crest, hi - lo).Face()
    return side, {
        "id": row["id"],
        "source_faces": row["faces"],
        "side": p["side"],
        "crest_radius_mm": crest,
        "crest_radius_hint_mm": p["major_diameter"] / 2,
        "crest_faces": p["crest_faces"],
        "root_radius_mm": root,
        "pitch_mm": p["pitch"],
        "hand": p["hand"],
        "cylinder_ends": [list(base), list(origin + axis * hi)],
        "ends_3d": [list(origin + axis * z) for z in (p["start"], p["end"])],
    }


def drawing_shape(shape, faces, records, volume):
    """Build an isolated presentation solid. Volume and dimension evidence stay on the STEP."""
    threads = [
        row for row in records if row["family"] == "modelled_threads" and row["evidence_status"] == "verified"
    ]
    if not threads:
        return shape, []
    sewing = BRepBuilderAPI_Sewing(TOL)
    removed, accepted = set(), []
    limit = 0
    for row in threads:
        if any(i < 0 or i >= len(faces) for i in row["faces"]):
            continue
        patch = envelope(row, faces)
        if not patch or removed.intersection(row["faces"]):
            continue
        side, data = patch
        a, b = map(Vec3, data["ends_3d"])
        limit += pi * (data["crest_radius_mm"] ** 2 - data["root_radius_mm"] ** 2) * a.distance(b)
        sewing.Add(side)
        accepted.append(data)
        removed.update(row["faces"])
    if not accepted:
        return shape, []
    for i, face, _, _ in faces:
        if i not in removed:
            sewing.Add(face)
    sewing.Perform()
    shells = shapes(sewing.SewedShape(), TopAbs_SHELL)
    if (
        sewing.NbFreeEdges()
        or sewing.NbMultipleEdges()
        or len(shells) != 1
        or not BRep_Tool.IsClosed_s(shells[0])
    ):
        return shape, []
    display = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shells[0])).Solid()
    if not BRepCheck_Analyzer(display).IsValid():
        return shape, []
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(display, props, 1e-9, True, False)
    delta = props.Mass() - volume
    if not isfinite(delta) or not 0 < delta <= limit + TOL:
        return shape, []
    return display, accepted


def side_lines(a, b, crest, root, visible, sectional):
    """Require two actual, visible crest generators before drawing the two thin roots."""
    unit = (b - a).orthogonal().normalize()
    if any(uncovered(a + unit * r, b + unit * r, visible) for r in (-crest, crest)):
        return
    for sign in (-1, 1):
        shift = unit * (sign * root)
        yield "THREAD", a + shift, b + shift
    for end in (a, b):
        limits = [(-crest, -root), (root, crest)] if sectional else [(-crest, crest)]
        for lo, hi in limits:
            for start, stop in uncovered(end + unit * lo, end + unit * hi, visible):
                yield "THREAD_END", start, stop


def has_side_view(views, thread):
    """Never substitute a smooth envelope if the required root lines would be invisible."""
    a, b = map(Vec3, thread["ends_3d"])
    axis = (b - a).normalize()
    for view in views.values():
        if abs(axis.dot(view["normal_toward_viewer"])) > TOL:
            continue
        x, y = Vec3(view["screen_right"]), Vec3(view["screen_up"])
        u, v = (Vec2(p.dot(x), p.dot(y)) for p in (a, b))
        visible = [tuple(map(Vec2, c["points"])) for c in view["visible"] if c["type"] == "line"]
        if any(side_lines(u, v, thread["crest_radius_mm"], thread["root_radius_mm"], visible, False)):
            return True
    return False


def thread_marks(select, threads):
    """Keep centre sections and ordinary views on the same measured thread limits."""
    if not threads:
        return []
    doc = select.doc
    for layer, width in (("THREAD", 25), ("THREAD_END", 50)):
        doc.layers.new(layer, dxfattribs={"lineweight": width})
    model = doc.modelspace()
    marks = []
    for thread in threads:
        a, b = map(Vec3, thread["ends_3d"])
        axis = (b - a).normalize()
        crest, root = thread["crest_radius_mm"], thread["root_radius_mm"]
        for name, view in select.views.items():
            section = not hasattr(view, "geo")
            geo = view.evidence if section else view.geo
            normal = Vec3(geo["normal_toward_viewer"])
            info = {"thread": thread["id"], "view": name}
            if not section and axis.cross(normal).magnitude < TOL:
                center = view.point(a)
                circle = view.circle(center, 2 * crest)
                if circle is not None:
                    arc = model.add_arc(center, root, 45, 315, dxfattribs={"layer": "THREAD"})
                    marks.append(
                        {
                            **info,
                            "handle": arc.dxf.handle,
                            "crest": circle.dxf.handle,
                            "center": list(center),
                            "radius": root,
                        }
                    )
                continue
            if abs(axis.dot(normal)) > TOL:
                continue
            sectional = False
            if section:
                o = Vec3(geo["origin_3d"])
                depth = (a - o).dot(normal)
                if depth > TOL:
                    continue
                x, y = Vec3(geo["screen_right"]), Vec3(geo["screen_up"])
                u, v = (view.origin + Vec2((p - o).dot(x), (p - o).dot(y)) for p in (a, b))
                if abs(depth) <= TOL:
                    sectional = True
                    visible = [(s + view.origin, t + view.origin) for h, s, t in view.edges]
                else:
                    # A boss behind the plane is still a visible external thread.
                    # Demand both projected crest lines, without drawing across the cut stock.
                    visible = []
                    for handle in geo["rear_visible"]:
                        e = doc.entitydb[handle]
                        if e.dxftype() == "LINE":
                            visible.append((Vec2(e.dxf.start), Vec2(e.dxf.end)))
                    sectional = abs(depth) < crest
            else:
                u, v = view.point(a), view.point(b)
                visible = [(Vec2(e.dxf.start), Vec2(e.dxf.end)) for e in view.edges if e.dxftype() == "LINE"]
            for layer, s, t in side_lines(u, v, crest, root, visible, sectional):
                edge = model.add_line(s, t, dxfattribs={"layer": layer})
                marks.append(
                    {**info, "handle": edge.dxf.handle, "layer": layer, "start": list(s), "end": list(t)}
                )
    return marks


def verify_threads(doc, marks):
    for mark in marks:
        e = doc.entitydb[mark["handle"]]
        layer = mark.get("layer", "THREAD")
        style = doc.layers.get(layer)
        if (
            e.dxf.layer != layer
            or style.is_off()
            or not style.dxf.plot
            or style.dxf.lineweight != (25 if layer == "THREAD" else 50)
        ):
            raise ValueError("螺纹规定画法的图层或线宽异常。")
        if "center" in mark:
            crest = doc.entitydb[mark["crest"]]
            if (
                e.dxftype() != "ARC"
                or crest.dxftype() != "CIRCLE"
                or e.dxf.center.distance(crest.dxf.center) > TOL
                or e.dxf.radius >= crest.dxf.radius
                or Vec2(e.dxf.center).distance(mark["center"]) > TOL
                or abs(e.dxf.radius - mark["radius"]) > TOL
                or abs((e.dxf.end_angle - e.dxf.start_angle) % 360 - 270) > TOL
            ):
                raise ValueError("外螺纹端视牙底弧或牙顶圆异常。")
        elif (
            e.dxftype() != "LINE"
            or max(Vec2(e.dxf.start).distance(mark["start"]), Vec2(e.dxf.end).distance(mark["end"])) > TOL
        ):
            raise ValueError("螺纹牙底线或终止线位置错误。")
