"""Measure the free parameters of the roll model from campaign 5.

Between corrections roll creeps at rate torque / (tilt * Hz). After a thruster
pulse it settles exponentially with time constant JX / (tilt * Hz). Only the
first two days are fitted; the rest is kept to check the result.
"""

import numpy as np

import params as p
from evidence.records import ARCSEC, WINDOW, pointing_error, wheel_speeds

TRAIN_HOURS = 48.0
# Settled corrections, hours after the window start. The other two in the first
# half have settled by the time the fit starts, so they say little about it.
TAILS = {"train": (8.87, 44.18), "check": (79.49,)}
# Quiet stretches between corrections, hours
COASTS = {
    "train": ((0.0, 8.6), (9.3, 14.5), (15.8, 20.4), (21.1, 32.1), (32.8, 43.9)),
    "check": ((44.6, 55.7), (56.4, 61.5), (62.8, 79.3), (79.9, 96.0)),
}


def bias_momentum(rw1, rw3):
    """Wheel momentum along body Z, N m s."""
    return p.AXIS_Z * p.ROTOR_INERTIA * p.RPM * (rw1 - rw3)


def series(campaign):
    x = pointing_error(campaign, "X")
    w = wheel_speeds(campaign)
    start = WINDOW[campaign][0]
    # the reported error has the opposite sign to physical roll
    return (
        (x["mjd"] - start) * 86400,
        -x["err"] * ARCSEC,
        (w["mjd"] - start) * 86400,
        bias_momentum(w["rw1"], w["rw3"]),
    )


def settling_time(t, roll, start):
    m = (t > start + 40) & (t < start + 700)
    s = t[m] - start
    grid = np.arange(15.0, 120.0, 0.5)
    cost = []
    for tau in grid:
        a = np.stack([np.ones_like(s), s, np.exp(-s / tau)], axis=1)
        fit = np.linalg.lstsq(a, roll[m], rcond=None)[0]
        cost.append(np.sum((roll[m] - a @ fit) ** 2))
    return grid[np.argmin(cost)]


def drift(t, roll, span):
    m = (t >= span[0] * 3600) & (t < span[1] * 3600)
    return np.polyfit(t[m], roll[m], 1)[0]


def fit():
    t, roll, tw, hz = series(5)
    k = [settling_time(t, roll, h * 3600) * np.interp(h * 3600, tw, hz) for h in TAILS["train"]]
    tilt = p.JX / np.mean(k)
    torque, weight = 0.0, 0.0
    for span in COASTS["train"]:
        h = np.interp(np.mean(span) * 3600, tw, hz)
        length = span[1] - span[0]
        torque += length * drift(t, roll, span) / ARCSEC * tilt * h
        weight += length
    m = (tw > 15.8 * 3600) & (tw < TRAIN_HOURS * 3600)
    return tilt, torque / weight, np.polyfit(tw[m], hz[m], 1)[0]


if __name__ == "__main__":
    t, roll, tw, hz = series(5)
    tilt, torque, load = fit()
    print(f"tilt {tilt:.3f}  roll torque {torque:.3e} N m  Z torque {load:.3e} N m")
    for kind, starts in TAILS.items():
        for h in starts:
            bias = np.interp(h * 3600, tw, hz)
            tau = settling_time(t, roll, h * 3600)
            want = p.JX / tilt / bias
            print(f"{kind} tail {h:6.2f} h  measured {tau:5.1f} s  model {want:5.1f} s")
    for kind, spans in COASTS.items():
        for span in spans:
            bias = np.interp(np.mean(span) * 3600, tw, hz)
            got = drift(t, roll, span) * 3600
            want = torque / (tilt * bias) * ARCSEC * 3600
            name = f"{kind} coast {span[0]:5.1f}-{span[1]:4.1f} h"
            print(f"{name}  flight {got:6.2f}  model {want:6.2f} arcsec/h")
