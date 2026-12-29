"""Makes the models of questions.py, with every dimension set here. The answers in questions.py are worked out from the
same numbers by formula. Never use these models to develop or tune SkimViewer, or the benchmark tests nothing any more.

    pip install cadquery==2.8.0
    python make.py          bearing and part files

The housing, the jig and the stand are made with build123d, in another venv than cadquery's:

    pip install build123d==0.13.0
    python make.py new      40-1180_A.step, 40-1180_B.step, V-208.step and stand_v3.stl
"""
import copy, math, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def new():
    """A milled housing in two revisions, a drill jig with its screws, and a phone stand to print."""
    from build123d import (Align, Axis, Box, BuildLine, BuildSketch, Compound, Cone, Cylinder, Plane, Polyline, Pos, RectangleRounded,
                           RegularPolygon, Rot, Solid, export_step, export_stl, extrude, make_face)

    def drill(d, depth, x=0, y=0, z=0):  # a cylinder upwards from z
        return Pos(x, y, z) * Cylinder(d / 2, depth, align=(Align.CENTER, Align.CENTER, Align.MIN))

    def block(x, y, z):
        return Box(x, y, z, align=(Align.CENTER, Align.CENTER, Align.MIN))

    def solid(shape, label):
        shape = Solid(shape.solid().wrapped)
        shape.label = label
        return shape

    def save(shape, file, date):  # the header names no person and no company
        export_step(shape, HERE / file)
        text, found = re.subn(r"FILE_NAME\(.*?\);", f"FILE_NAME('{file}','{date}',(''),(''),'','','');", (HERE / file).read_text("utf-8"), count=1, flags=re.S)
        assert found == 1
        (HERE / file).write_text(text, "utf-8")

    # A housing half of 160 x 110 x 40. In revision B the big bore is 52 instead of 47, and one screw hole is 3 mm further on
    screws = [(-72.5, -47.5), (0, -47.5), (72.5, -47.5), (-72.5, 47.5), (0, 47.5), (72.5, 47.5)]
    moved = [(x + 3 if (x, y) == (0, 47.5) else x, y) for x, y in screws]
    for rev, date, bore, holes in (("A", "2026-03-04T15:12:33", 47, screws), ("B", "2026-06-18T09:05:51", 52, moved)):
        half = block(160, 110, 40) - Pos(0, 0, 12) * extrude(RectangleRounded(130, 80, 4), 28)  # the pocket: 28 deep, corners of radius 4
        half -= drill(bore, 12, -30) + drill(32, 12, 35)
        for x, y in holes:
            half -= drill(6.6, 40, x, y) + drill(11, 6.5, x, y)
        for y in (-25, 25):  # blind holes of 6.8 for a motor plate, with the tip of the drill. No thread is stated
            for z in (12, 28):
                tool = drill(6.8, 10) + Pos(0, 0, 10) * Cone(3.4, 0, 3.4 / math.tan(math.radians(59)), align=(Align.CENTER, Align.CENTER, Align.MIN))
                half -= Pos(80, y, z) * Rot(0, -90, 0) * tool
        save(solid(half, "gearbox housing half"), f"40-1180_{rev}.step", date)

    # A jig of 38 parts. Threads are plain cylinders of the nominal size. One M8 screw is 30 long instead of 25: below the plate of
    # 12 it sticks out 18, into a hole of 16
    def screw(d, length, head, hexagon, label):
        return solid(drill(head, d) + drill(d, length, z=-length) - Pos(0, 0, d / 2) * extrude(RegularPolygon(hexagon / 2, 6, major_radius=False), d / 2), label)

    base, top, upright, strip = block(200, 120, 20), block(180, 100, 12), block(20, 100, 80), block(120, 20, 8)
    corners = [(x, y) for x in (-70, 70) for y in (-35, 35)]
    for x, y in corners:
        base -= drill(9, 20, x, y) + drill(15, 8, x, y)
        top -= drill(9, 12, x, y)
    for y in (-35, 35):
        upright -= drill(8, 16, 0, y) + drill(8, 16, 0, y, 64)
    for x in (-40, 0, 40):
        strip -= drill(6.6, 8, x)
        for y in (-30, 30):
            top -= drill(6.6, 12, x, y)
    parts = [solid(base, "base plate")]

    def put(part, at):
        parts.append(at * copy.copy(part))
        parts[-1].label = part.label

    for x in (-70, 70):
        put(solid(upright, "upright"), Pos(x, 0, 20))
    put(solid(top, "top plate"), Pos(0, 0, 100))
    for y in (-30, 30):
        put(solid(strip, "locating strip"), Pos(0, y, 112))
    m8, m8_long, m6 = screw(8, 25, 13, 6, "ISO 4762 M8x25"), screw(8, 30, 13, 6, "ISO 4762 M8x30"), screw(6, 30, 10, 5, "ISO 4762 M6x30")
    washer = solid(drill(12, 1.6) - drill(6.4, 1.6), "ISO 7089 M6")
    nut = solid(extrude(RegularPolygon(5, 6, major_radius=False), 5.2) - drill(6, 5.2), "ISO 4032 M6")
    for x, y in corners:
        put(m8_long if (x, y) == (-70, 35) else m8, Pos(x, y, 112))
        put(m8, Pos(x, y, 8) * Rot(180, 0, 0))
    for x in (-40, 0, 40):
        for y in (-30, 30):
            for part, z in (washer, 120), (m6, 121.6), (washer, 98.4), (nut, 93.2):
                put(part, Pos(x, y, z))
    save(Compound(label="drill jig", children=parts), "V-208.step", "2026-05-11T16:27:18")

    # A phone stand, 80 wide, leaning 70 degrees. The phone stands in a slot of 12, measured across the back
    a = math.radians(70)
    up, front, foot = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)), (25, 14)

    def at(u, f):
        return foot[0] + u * up[0] + f * front[0], foot[1] + u * up[1] + f * front[1]

    def down_to(p, z):
        return p[0] - (p[1] - z) * up[0] / up[1], z

    side = [down_to(at(0, 17), 0), (100, 0), (100, 6), down_to(at(0, -6), 6), at(110, -6), at(110, 0), at(0, 0), at(0, 12), at(10, 12), at(10, 17)]
    export_stl(extrude(Plane.XZ * make_face(Polyline(*side, close=True)), 80), HERE / "stand_v3.stl")


if sys.argv[1:] == ["new"]:
    new()
    sys.exit()

import cadquery as cq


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
