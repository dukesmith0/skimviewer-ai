"""Makes the models of questions.py, with every dimension set here. The answers in questions.py are worked out from the
same numbers by formula. Never use these models to develop or tune SkimViewer, or the benchmark tests nothing any more.

    pip install cadquery==2.8.0
    python make.py
"""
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


def save(file, *parts):
    assembly = cq.Assembly(name="assembly")
    for name, shape in parts:
        assembly.add(shape, name=name)
    assembly.export(str(HERE / file))


save("bearing.step", ("bearing", bearing(20)))
save("bearing_new.step", ("bearing", bearing(22)))
shaft = cq.Workplane(origin=(0.25, 0, -10)).circle(9.6).extrude(60)  # 0.25 mm off the middle of the bore
save("bearing_with_shaft.step", ("bearing", bearing(20)), ("shaft", shaft))
