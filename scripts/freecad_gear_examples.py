"""Opt-in STEP test fixtures for FreeCADCmd with PartDesign's bundled fcgear."""

import json
import math
from pathlib import Path

import FreeCAD as App
import Part
from fcgear import fcgear, involute

V = App.Vector


def blank(teeth, module, width, internal=False, shift=0):
    builder = fcgear.FCWireBuilder()
    generate = involute.CreateInternalGear if internal else involute.CreateExternalGear
    generate(builder, module, teeth, 20, addCoeff=1, dedCoeff=1.25, shiftCoeff=shift)
    profile = Part.Wire([o.toShape() for o in builder.wire])
    body = Part.Face(profile).extrude(V(0, 0, width))
    return Part.makeCylinder(50, width).cut(body) if internal else body


def examples():
    pinion = blank(24, 2, 12).fuse(Part.makeCylinder(14, 18)).cut(Part.makeCylinder(7, 20)).removeSplitter()
    yield "external", pinion, "external", 24, 2, 0
    yield "keyed", pinion.cut(Part.makeBox(4, 9, 20, V(-2, 0, -1))), "external", 24, 2, 0
    ring = blank(36, 2, 16, internal=True)
    yield "internal", ring, "internal", 36, 2, 0
    for n in range(6):
        angle = math.radians(13 + 60 * n)
        center = V(44 * math.cos(angle), 44 * math.sin(angle), -1)
        ring = ring.cut(Part.makeCylinder(2.5, 18, center))
    yield "mounted", ring, "internal", 36, 2, 0
    shifted = blank(25, 1.5, 10, shift=0.35).cut(Part.makeCylinder(5, 10))
    shifted.rotate(V(), V(1, 2, 3), 37)
    shifted.translate(V(845, -33, 80))
    yield "shifted", shifted, "external", 25, 1.5, 0.35


def generate_examples():
    dest = Path.cwd() / "work/gear-fixtures"
    dest.mkdir(parents=True, exist_ok=False)
    volumes = {}
    for name, shape, kind, z, module, shift in examples():
        if not shape.isValid() or len(shape.Solids) != 1:
            raise ValueError(name)
        shape.exportStep(str(dest / (name + ".stp")))
        volumes[name] = shape.Volume
        data = {
            "kind": kind,
            "teeth": z,
            "module_mm": module,
            "pressure_angle_deg": 20,
            "profile_shift": shift,
        }
        (dest / (name + ".json")).write_text(json.dumps(data, indent=2), encoding="utf-8")
    (dest / "volumes.json").write_text(json.dumps(volumes, indent=2), encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    generate_examples()
