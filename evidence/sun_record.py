"""What the record of campaign 5 says about sunlight, with no force model.

Between two chances to fire nothing but sunlight adds momentum. The wheels take up
the Z torque, so it is the slope of their stored momentum. The part they cannot
take makes roll creep, and roll speed times tilt times stored momentum gives it.
"""

from dataclasses import dataclass
from itertools import pairwise

import numpy as np

import params as p
from evidence.records import ARCSEC, DATA, read_rows
from evidence.roll_from_stars import BORESIGHT, sky_basis

CAMPAIGN_5 = (57139.0, 57213.9)
HALF = 57176.0  # the fit stops here
SETTLE, REFILL = 1200.0, 2.0  # s to skip after a chance to fire, N m s

# Spin axes of wheels 1 and 3, one per column, SOURCES.md. The plant still uses
# the older assumed axes.
AXES = np.array([[0.574, 0.574], [0.485, 0.485], [0.660, -0.660]])
TILT = AXES[0, 0] / AXES[1, 0]


@dataclass
class Stretch:
    mjd: float
    z_torque: float  # N m
    roll_torque: float  # N m, X torque minus tilt times Y torque


def sun_vectors(name="horizons_c5.txt", campaign=5):
    """Days, distance in AU and unit vector to the Sun in body axes."""
    rows = [r.split(",") for r in (DATA / name).read_text().splitlines()]
    rows = [r for r in rows if len(r) > 7 and "A.D." in r[1]]
    place = np.array([[float(v) for v in r[2:5]] for r in rows])
    far = np.linalg.norm(place, axis=1)
    ra, dec, roll = BORESIGHT[campaign]
    x, east, north = sky_basis(ra, dec)
    y = east * np.cos(np.radians(roll)) + north * np.sin(np.radians(roll))
    body = np.array([x, y, np.cross(x, y)])
    return np.array([float(r[0]) for r in rows]) - 2400000.5, far, -place / far[:, None] @ body.T


def sun_at(mjd):
    days, far, sun = sun_vectors()
    s = np.stack([np.interp(mjd, days, sun[:, i]) for i in range(3)], axis=-1)
    return s / np.linalg.norm(s, axis=-1, keepdims=True), np.interp(mjd, days, far)


def stretches():
    """All the quiet stretches of campaign 5 that have no wheel refill."""
    e = read_rows("c5_full_AttitudeErrors", ["mx", "my", "mz", "dx", "dy", "dz"], CAMPAIGN_5)
    w = read_rows("c5_full_ReactionWheelSpeeds", ["rw1", "rw2", "rw3", "rw4"], CAMPAIGN_5)
    e = e[np.isfinite(e["mx"])]
    t, tw = ((r["mjd"] - CAMPAIGN_5[0]) * 86400 for r in (e, w))
    roll = -e["mx"]  # reported with the opposite sign
    stored = p.ROTOR_INERTIA * p.RPM * AXES[2, 0] * (w["rw1"] - w["rw3"])

    new = np.flatnonzero(np.diff(e["lc"]) > 0) + 1
    # the corrections all share one place in a cycle of twelve long cadences
    jump = [abs(np.median(roll[i + 15 : i + 30]) - np.median(roll[i - 15 : i])) for i in new[1:-1]]
    phase = e["lc"][new[1:-1]] % 12
    jump = np.minimum(jump, 50 / ARCSEC)
    chance = max(range(12), key=lambda k: jump[phase == k].sum())
    edges = np.r_[t[0], t[new[e["lc"][new] % 12 == chance]], t[-1]]

    out = []
    for a, b in pairwise(edges):
        m = (t > a + SETTLE) & (t < b - 120)
        n = (tw > a + 180) & (tw < b - 180)
        if not 8640 < b - a < 51840 or m.sum() < 200 or n.sum() < 20 or np.ptp(stored[n]) > REFILL:
            continue
        speed = np.polyfit(t[m], roll[m], 1)[0]
        out.append(
            Stretch(
                CAMPAIGN_5[0] + (a + b) / 2 / 86400,
                np.polyfit(tw[n], stored[n], 1)[0],
                speed * TILT * stored[n].mean(),
            )
        )
    return out


def table():
    """Day, Z torque and roll torque of every stretch as arrays."""
    s = stretches()
    return tuple(np.array([getattr(x, k) for x in s]) for k in ("mjd", "z_torque", "roll_torque"))
