"""Pairwise interference checks for small assemblies. Never sum their volumes."""

import math
from collections import Counter
from itertools import combinations

from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_SOLID
from project_step import shapes

CONTACT = 1e-5
TINY_VOLUME = 1e-6
MAX_BODIES = 32


def bounds(body):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(body, box, False, False)
    return box.CornerMin().Coord(), box.CornerMax().Coord()


def pair(a, b, box_a, box_b):
    la, ha = box_a
    lb, hb = box_b
    gaps = [max(lb[i] - ha[i], la[i] - hb[i], 0) for i in range(3)]
    if max(gaps) > CONTACT:
        return {"result": "apart", "aabb_gap_lower_mm": math.hypot(*gaps)}
    try:
        common = BRepAlgoAPI_Common(a, b)
        if not common.IsDone() or common.Shape().IsNull() or not BRepCheck_Analyzer(common.Shape()).IsValid():
            return {"result": "check", "reason": "boolean"}
        solids = shapes(common.Shape(), TopAbs_SOLID)
        if solids:
            volume = 0.0
            for solid in solids:
                props = GProp_GProps()
                BRepGProp.VolumeProperties_s(solid, props, 1e-9, True, False)
                if not math.isfinite(props.Mass()) or props.Mass() <= TINY_VOLUME:
                    return {"result": "check", "reason": "sliver"}
                volume += props.Mass()
            return {"result": "overlap", "volume_mm3": volume}
        dist = BRepExtrema_DistShapeShape(a, b)
        if not dist.IsDone() or not math.isfinite(dist.Value()) or dist.InnerSolution():
            return {"result": "check", "reason": "distance"}
        return {"result": "near" if dist.Value() <= CONTACT else "apart", "surface_gap_mm": dist.Value()}
    except (RuntimeError, ValueError) as exc:
        return {"result": "check", "reason": str(exc)}


def inspect_assembly(shape):
    parts = shapes(shape, TopAbs_SOLID)
    if len(parts) > MAX_BODIES:
        return {"checked": False, "reason": "实体超过 32 个，需按子装配复查。"}
    boxes = [bounds(s) for s in parts]
    tests = [
        dict(index=[i + 1, j + 1], **pair(parts[i], parts[j], boxes[i], boxes[j]))
        for i, j in combinations(range(len(parts)), 2)
    ]
    return {
        "checked": True,
        "threshold_mm": CONTACT,
        "counts": dict(Counter(t["result"] for t in tests)),
        "pairs": tests,
    }
