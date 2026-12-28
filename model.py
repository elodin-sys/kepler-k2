"""Kepler for the 3D view, built from boxes and cylinders.

The surfaces that sunlight pushes on stand where sunlight.py has them, and the thrusters
where thrusters.py has them. The telescope tube is only for looks. Places are measured
from the centre of mass, so the model turns about the right point.
"""

import numpy as np
from elodin import ui

import sunlight
import thrusters

PANEL = ui.color(45, 70, 150)
BODY = ui.color(200, 200, 205)
TUBE = ui.color(150, 150, 158)
SHADE = ui.color(215, 185, 120)
JET = ui.color(255, 90, 60)

BUS_HEIGHT = 0.75
BUS_ACROSS = 1.8  # between two flat sides
TUBE_RADIUS, TUBE_TOP = 0.62, 4.4
THICK = 0.04


def part(pose, mesh, place, turn=""):
    x, y, z = np.array(place) - [sunlight.FITTED.along, 0.0, 0.0]
    return ui.object_3d(
        f"{pose}.translate({x:.3f}, {y:.3f}, {z:.3f}){turn}", mesh=mesh, orientation="absolute"
    )


def facing(normal):
    """Degrees to turn about X so that +Z points along a normal without X part."""
    return np.degrees(np.arctan2(-normal[1], normal[2]))


def kepler(pose):
    parts = []
    # three crossed boxes make a six-sided bus
    side = BUS_ACROSS / np.sqrt(3)
    for turn in (0, 60, 120):
        mesh = ui.box(BUS_HEIGHT, side, BUS_ACROSS, color=BODY)
        parts.append(part(pose, mesh, (BUS_HEIGHT / 2, 0, 0), f".rotate_x({turn})"))

    height = TUBE_TOP - BUS_HEIGHT
    mesh = ui.cylinder(TUBE_RADIUS, height, color=TUBE)
    parts.append(part(pose, mesh, (BUS_HEIGHT + height / 2, 0, 0), ".rotate_z(90)"))

    for name, area, normal, place in sunlight.SURFACES:
        if "panel" not in name and "sunshade" not in name:
            continue
        # panels start at the top of the bus, the sunshade where the panels end
        low = BUS_HEIGHT if "panel" in name else 2 * 2.30 - BUS_HEIGHT
        length = 2 * (place[0] - low)
        mesh = ui.box(length, area / length, THICK, color=PANEL if "panel" in name else SHADE)
        parts.append(part(pose, mesh, place, f".rotate_x({facing(normal):.1f})"))

    for y, z, *_ in thrusters.JETS:
        parts.append(part(pose, ui.sphere(0.07, color=JET), (thrusters.HEIGHT, y, z)))
    return parts
