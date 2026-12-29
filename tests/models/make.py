"""Makes the models of questions.py, with every dimension set here. The answers in questions.py are worked out from the
same numbers by formula. Never use these models to develop or tune SkimViewer, or the benchmark tests nothing any more.

    pip install cadquery==2.8.0
    python make.py
"""
import math
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent


def bearing(bore):
    """A plate of 90 x 60 x 12 with a boss of 36 x 28 on it. One corner is cut off by 10 mm, the others are round."""
    plate = cq.Workplane().box(90, 60, 12, centered=(True, True, False))
    plate = plate.edges("|Z and >X and <Y").chamfer(10)
    plate = plate.edges("|Z and >Y").fillet(10).edges("|Z and <X and <Y").fillet(10)
    plate = plate.faces("<Z").workplane(origin=(0, 0, 0)).pushPoints([(x, y) for x in (-35, 35) for y in (-20, 20)]).hole(7)
    return plate.union(cq.Workplane(origin=(0, 0, 12)).circle(18).extrude(28)).cut(cq.Workplane().circle(bore / 2).extrude(40))


def gear(teeth=20, module=2, width=10):
    """A spur gear with involute teeth at 20 degrees, a hub, a bore of 10 and a keyway."""
    pitch, slope = teeth * module / 2, math.radians(20)
    base, root, top = pitch * math.cos(slope), pitch - 1.25 * module, pitch + module

    def flank(r):  # half the angle of a tooth at this radius
        a = math.acos(base / r)
        return math.pi / 2 / teeth + math.tan(slope) - slope - math.tan(a) + a

    def at(r, angle):
        return r * math.cos(angle), r * math.sin(angle)

    radii = [base + (top - base) * i / 8 for i in range(9)]
    tooth = cq.Workplane().moveTo(*at(root - 2, -flank(base))).lineTo(*at(base, -flank(base))).spline([at(r, -flank(r)) for r in radii[1:]], includeCurrent=True)
    tooth = tooth.threePointArc((top, 0), at(top, flank(top))).spline([at(r, flank(r)) for r in radii[-2::-1]], includeCurrent=True).lineTo(*at(root - 2, flank(base))).close().extrude(width)
    wheel = cq.Workplane().circle(root).extrude(width).union(cq.Workplane().circle(11).extrude(width + 8))
    for i in range(teeth):
        wheel = wheel.union(tooth.rotate((0, 0, 0), (0, 0, 1), 360 * i / teeth))
    return wheel.cut(cq.Workplane().circle(5).extrude(width + 8)).cut(cq.Workplane().center(5, 0).rect(3, 3).extrude(width + 8))


def leaf(side, knuckles):
    """One half of a hinge of 60 x 60, opened flat: a plate with three countersunk holes, and its knuckles around the x axis."""
    plate = cq.Workplane().box(60, 25.5, 2.5).translate((0, 17.25, 0)).faces(">Z").workplane(origin=(0, 0, 0)).pushPoints([(-20, 20), (0, 14), (20, 20)]).cskHole(4, 8, 90)
    for i in knuckles:
        x = 12 * i - 24
        plate = plate.union(cq.Workplane().box(11.7, 5, 2.5).translate((x, 2.5, 0))).union(cq.Workplane("YZ", origin=(x - 5.85, 0, 0)).circle(4).extrude(11.7))
    plate = plate.cut(cq.Workplane("YZ", origin=(-40, 0, 0)).circle(2.1).extrude(80))
    return plate if side > 0 else plate.mirror("XZ")


def save(file, *parts):
    assembly = cq.Assembly(name="assembly")
    for name, shape in parts:
        assembly.add(shape, name=name)
    assembly.export(str(HERE / file))


save("bearing.step", ("bearing", bearing(20)))
save("bearing_new.step", ("bearing", bearing(22)))
shaft = cq.Workplane(origin=(0.25, 0, -10)).circle(9.6).extrude(60)  # 0.25 mm off the middle of the bore
save("bearing_with_shaft.step", ("bearing", bearing(20)), ("shaft", shaft))
# What is it? Nothing in these two files may name the part: not the file, not a body
save("part_a.step", ("body", gear()))
pin = cq.Workplane("YZ", origin=(-30, 0, 0)).circle(2).extrude(60).union(cq.Workplane("YZ", origin=(-31.5, 0, 0)).circle(3.5).extrude(1.5))
save("part_b.step", ("body 1", leaf(1, (0, 2, 4))), ("body 2", leaf(-1, (1, 3))), ("body 3", pin))
