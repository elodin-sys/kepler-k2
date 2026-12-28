"""What the flight record says about sunlight, with no force model.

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
JUMP = 2.0 / ARCSEC  # change between two 40 s averages that only thrusters can make
STORED = p.ROTOR_INERTIA * p.RPM * p.AXIS_Z  # N m s for each rpm of difference


@dataclass
class Stretch:
    mjd: float
    z_torque: float  # N m
    roll_torque: float  # N m, X torque minus tilt times Y torque


def sun_vectors(campaign=5):
    """Days, distance in AU and unit vector to the Sun in body axes."""
    rows = [r.split(",") for r in (DATA / f"horizons_c{campaign}.txt").read_text().splitlines()]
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


def quiet(files="c5_full", window=CAMPAIGN_5):
    """Quiet stretches between chances to fire that have no wheel refill: seconds and
    roll in rad, then seconds and rpm difference of the wheels, then both ends."""
    e = read_rows(f"{files}_AttitudeErrors", ["mx", "my", "mz", "dx", "dy", "dz"], window)
    w = read_rows(f"{files}_ReactionWheelSpeeds", ["rw1", "rw2", "rw3", "rw4"], window)
    e = e[np.isfinite(e["mx"])]
    t, tw = ((r["mjd"] - window[0]) * 86400 for r in (e, w))
    roll = -e["mx"]  # reported with the opposite sign
    speed = w["rw1"] - w["rw3"]

    new = np.flatnonzero(np.diff(e["lc"]) > 0) + 1
    # the corrections all share one place in a cycle of twelve long cadences
    jump = [abs(np.median(roll[i + 15 : i + 30]) - np.median(roll[i - 15 : i])) for i in new[1:-1]]
    phase = e["lc"][new[1:-1]] % 12
    jump = np.minimum(jump, 50 / ARCSEC)
    chance = max(range(12), key=lambda k: jump[phase == k].sum())
    edges = np.r_[t[0], t[new[e["lc"][new] % 12 == chance]], t[-1]]

    for a, b in pairwise(edges):
        # after a wheel refill there is one more correction, about an hour in
        inside = np.flatnonzero((t[:-1] > a) & (t[1:] < b - 120) & (np.abs(np.diff(roll)) > JUMP))
        start = t[inside[-1] + 1] if len(inside) else a
        m = (t > start + SETTLE) & (t < b - 120)
        n = (tw > a + 180) & (tw < b - 180)
        if not 8640 < b - a < 51840 or m.sum() < 200 or n.sum() < 20:
            continue
        if np.ptp(speed[n]) * STORED > REFILL:
            continue
        yield t[m], roll[m], tw[n], speed[n], a, b


def stretches(files="c5_full", window=CAMPAIGN_5):
    """The torques in each quiet stretch between these days."""
    out = []
    for t, roll, tw, speed, a, b in quiet(files, window):
        stored = STORED * speed
        out.append(
            Stretch(
                window[0] + (a + b) / 2 / 86400,
                np.polyfit(tw, stored, 1)[0],
                np.polyfit(t, roll, 1)[0] * p.TILT * stored.mean(),
            )
        )
    return out


def table(*where):
    """Day, Z torque and roll torque of every stretch as arrays."""
    s = stretches(*where)
    return tuple(np.array([getattr(x, k) for x in s]) for k in ("mjd", "z_torque", "roll_torque"))
