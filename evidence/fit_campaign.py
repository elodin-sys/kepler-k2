"""Measure what one campaign's sunlight did to the real spacecraft.

Kepler could fire only every twelfth long cadence, so roll between two such
times is free drift. Its slope times the stored momentum gives the roll torque.
The tilt comes from campaign 5 and is not fitted again.

    python -m evidence.fit_campaign 5
"""

import sys

import numpy as np

import params as p
from evidence.fit_roll import series
from evidence.records import ARCSEC, guide_star_burst, pointing_error, wheel_speeds

SETTLE = 1200  # s to skip after each chance to fire
RESET = 3.0  # N m s, a jump this large in a stretch means the wheels were refilled


def stretches(campaign):
    """Start and end in seconds of every span without a chance to fire."""
    x = pointing_error(campaign, "X")
    t, roll, *_ = series(campaign)
    lc = x["lc"]
    starts = np.flatnonzero(np.diff(lc) > 0) + 1
    step = []
    for i in starts:
        before, after = (t > t[i] - 600) & (t < t[i]), (t > t[i] + 600) & (t < t[i] + 1200)
        moved = before.any() and after.any()
        step.append(np.median(roll[after]) - np.median(roll[before]) if moved else 0.0)
    step = np.minimum(np.abs(step), 50)
    # which of the twelve possible phases holds the corrections
    phase = lc[starts] % 12
    best = max(range(12), key=lambda k: step[phase == k].sum())
    edges = [t[i] for i in starts[phase == best]]
    return list(zip([t[0], *edges], [*edges, t[-1]]))


def roll_torque(campaign):
    t, roll, tw, hz = series(campaign)
    hours, torque = [], []
    for a, b in stretches(campaign):
        m = (t > a + SETTLE) & (t < b - 60)
        load = hz[(tw > a) & (tw < b)]
        if b - a < 3600 or len(load) < 5 or np.ptp(load) > RESET:
            continue
        slope = np.polyfit(t[m], roll[m], 1)[0] / ARCSEC
        hours.append((a + b) / 7200)
        torque.append(slope * p.TILT * load.mean())
    return np.array(hours), np.array(torque)


def z_torque(campaign):
    """Mean slope of the stored momentum, leaving out refills."""
    *_, tw, hz = series(campaign)
    step = np.diff(hz)
    keep = np.abs(step) < 0.3
    return step[keep].sum() / np.diff(tw)[keep].sum()


if __name__ == "__main__":
    c = int(sys.argv[1])
    hours, torque = roll_torque(c)
    w = wheel_speeds(c)
    _, xy, _ = guide_star_burst(c)
    noise = np.diff(xy, axis=0).std(axis=0).mean(axis=1) / np.sqrt(2)
    print("wheels at the start, rpm", w["rw1"][:5].mean().round(), w["rw3"][:5].mean().round())
    print(f"Z torque {z_torque(c):.3e} N m")
    print("guide noise, pixels", noise.round(4).tolist())
    print("roll torque, hours and 1e-9 N m")
    for h, v in zip(hours, torque):
        print(f"  {h:5.1f} {v * 1e9:7.1f}")
