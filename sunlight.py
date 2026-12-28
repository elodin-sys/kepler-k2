"""Push and twist from sunlight on a simple Kepler made of flat surfaces.

Body axes: X along the telescope, Y the Sun side, Z completes the set. Places are
in metres from a point on the telescope axis at the bottom of NASA's model. Areas,
directions and places are measured from that model, see SOURCES.md.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import params as p

C30, S30 = np.sqrt(3) / 2, 0.5

# name, area m^2, outward direction, middle of the surface
SURFACES = [
    ("ridge panel +Z", 3.31, (0, C30, S30), (2.30, 0.816, 0.471)),
    ("ridge panel -Z", 3.31, (0, C30, -S30), (2.30, 0.816, -0.471)),
    ("side panel +Z", 2.08, (0, 0, 1), (1.91, 0.126, 0.943)),
    ("side panel -Z", 2.08, (0, 0, -1), (1.91, 0.126, -0.943)),
    # hexagonal bus, 0.9 m from the axis to each face and 0.75 m high
    ("bus front +Z", 0.78, (0, C30, S30), (0.38, 0.78, 0.45)),
    ("bus front -Z", 0.78, (0, C30, -S30), (0.38, 0.78, -0.45)),
    ("bus side +Z", 0.78, (0, 0, 1), (0.38, 0, 0.9)),
    ("bus side -Z", 0.78, (0, 0, -1), (0.38, 0, -0.9)),
    ("bus bottom", 2.81, (-1, 0, 0), (0, 0, 0)),
    # the part of the round sunshade that sticks out above the panels
    ("sunshade +Z", 0.52, (0, C30, S30), (4.14, 0.55, 0.32)),
    ("sunshade -Z", 0.52, (0, C30, -S30), (4.14, 0.55, -0.32)),
]
AREA = np.array([s[1] for s in SURFACES])
NORMAL = np.array([s[2] for s in SURFACES], float)
PLACE = np.array([s[3] for s in SURFACES], float)


@dataclass
class Fit:
    shine: float  # part of the light reflected like a mirror, the rest is absorbed
    along: float  # centre of mass along the telescope, m
    side: float  # centre of mass along Z, m


# Fitted on the first half of campaign 5, Z torque alone, evidence/fit_sun.py
FITTED = Fit(shine=0.427, along=1.016, side=0.0)


def forces(sun, range_au, shine, xp=np):
    """Force on each surface in N. sun is the unit vector towards the Sun."""
    facing = xp.maximum(NORMAL @ sun, 0.0)
    push = p.solar_pressure(range_au) * AREA * facing
    absorbed = -(1 - shine) * push[:, None] * sun
    mirrored = -2 * shine * (push * facing)[:, None] * NORMAL
    return absorbed + mirrored


def torque(sun, range_au, fit, xp=np):
    """Total torque about the centre of mass, N m, body axes."""
    arm = PLACE - np.array([fit.along, 0.0, fit.side])
    return xp.cross(arm, forces(sun, range_au, fit.shine, xp)).sum(axis=0)


def sun_path(campaign, begin_mjd, hours):
    """Sun direction in body axes and distance at these hours, from sun.json."""
    book = json.loads((Path(__file__).parent / "sun.json").read_text())
    if str(campaign) not in book:
        raise SystemExit(f"sun.json has no Sun direction for campaign {campaign}")
    path = book[str(campaign)]
    when = begin_mjd + np.asarray(hours) / 24
    sun = np.stack([np.interp(when, path["mjd"], v) for v in np.transpose(path["sun"])], axis=-1)
    sun /= np.linalg.norm(sun, axis=-1, keepdims=True)
    return sun, np.interp(when, path["mjd"], path["range_au"])
