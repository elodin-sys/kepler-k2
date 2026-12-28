"""How fast roll settles after a thruster correction, all of campaign 5.

While roll moves, the stored wheel momentum H pushes on Y. The wheels cancel that,
but their axes also have an X part, so cancelling Y pushes back on roll:

    JX dw/dt = -tilt * H * w,   settling time = JX / (tilt * H)

The tilt comes from the published wheel axes. Nothing here is fitted to the model.

    python -m evidence.roll_settling
"""

import numpy as np

import params as p
from evidence.records import ARCSEC, read_rows
from evidence.sun_record import CAMPAIGN_5

PHASE = 5  # corrections come after the long cadences with this remainder by 12
STILL, TAIL = 20.0, 600.0  # s after the last jump: let Y and Z calm down, then fit


def corrections():
    """Seconds, roll in arcsec and wheel speed difference in rpm around each one."""
    e = read_rows("c5_full_ADATTERRX", ["err"], CAMPAIGN_5)
    w = read_rows("c5_full_ReactionWheelSpeeds", ["rw1", "rw2", "rw3", "rw4"], CAMPAIGN_5)
    e = e[np.isfinite(e["err"])]
    t, tw = ((r["mjd"] - CAMPAIGN_5[0]) * 86400 for r in (e, w))
    roll, speed = -e["err"] * ARCSEC, w["rw1"] - w["rw3"]
    new = np.flatnonzero(np.diff(e["lc"]) > 0) + 1
    for i in new[e["lc"][new] % 12 == PHASE]:
        near = (tw > t[i] - 600) & (tw < t[i] + 2000)
        if near.sum() < 5 or np.ptp(speed[near]) > 120:  # a gap or a wheel refill
            continue
        m = (t > t[i] - 300) & (t < t[i] + 1700)
        yield t[m] - t[i], roll[m], np.interp(t[i], tw, speed)


def settle(x, y):
    """Settling time, step in arcsec, size of the tail and misfit, or None."""
    # a jet moves roll by more than an arcsec a second, noise by about 0.3
    jump = np.flatnonzero((np.abs(np.diff(y)) > 3.0) & (np.diff(x) < 6))
    if not len(jump) or x[jump[0]] < -200:
        return None
    last = x[jump[-1] + 1]
    k = (x > last + STILL) & (x < last + STILL + TAIL)
    if k.sum() < 120:
        return None
    s, r = x[k] - x[k][0], y[k]
    best = None
    for tau in np.arange(10.0, 150.0, 0.5):
        a = np.stack([np.ones_like(s), s, np.exp(-s / tau)], axis=1)
        c = np.linalg.lstsq(a, r, rcond=None)[0]
        miss = np.sqrt(np.mean((r - a @ c) ** 2))
        if best is None or miss < best[2]:
            best = (tau, c[2], miss)
    step = r[-20:].mean() - y[x < x[jump[0]] - 10].mean()
    return best[0], step, best[1], best[2]


def measured():
    """Settling time, step and speed difference for the clean corrections."""
    out = []
    for x, y, speed in corrections():
        r = settle(x, y)
        # one clean tail, large enough to measure, still moving the way of the step
        if r and r[3] < 0.5 and abs(r[2]) > 5 and r[1] * r[2] < 0:
            out.append((r[0], r[1], speed))
    return np.array(out).T


def predicted_time(speed, jx, rotor=p.ROTOR_INERTIA):
    return jx / (p.TILT * p.AXIS_Z * rotor * p.RPM * speed)


# Roll inertia from the press kit masses. Low: solid bus and photometer. High: all
# mass in the outer walls. Bus: hexagon with 1.04 m sides. Photometer: 0.7 m radius.
BUS, PHOTOMETER = 562.7, 478.0
JX_LOW = BUS * 5 / 12 * 1.04**2 + PHOTOMETER * 0.7**2 / 2
JX_HIGH = BUS * 5 / 6 * 1.04**2 + PHOTOMETER * 0.7**2


def main():
    tau, step, speed = measured()
    k = tau * speed
    spread = 1.4826 * np.median(np.abs(k - np.median(k)))
    line, cov = np.polyfit(np.log(speed), np.log(tau), 1, cov=True)
    print(
        f"{len(tau)} corrections, steps {np.percentile(np.abs(step), [5, 50, 95]).round(1)} arcsec"
    )
    print(
        f"settling time x speed {np.median(k) / 1e3:.0f} +- {spread / len(k) ** 0.5 / 1e3:.0f}"
        f" thousand s rpm, goes with speed to the power {line[0]:.2f} +- {cov[0, 0] ** 0.5:.2f}"
    )
    print("rpm difference   flight   low  high  cylinder, s")
    for a, b in ((5500, 6700), (6700, 7400), (7400, 8100), (8100, 9500)):
        m = (speed >= a) & (speed < b)
        if m.any():
            v = speed[m].mean()
            low, high, whole = (predicted_time(v, j) for j in (JX_LOW, JX_HIGH, p.JX))
            print(
                f"{v:8.0f} ({m.sum():2d}) {np.median(tau[m]):8.1f} {low:6.1f} {high:5.1f} {whole:6.1f}"
            )
    print(f"roll inertia: low {JX_LOW:.0f}, high {JX_HIGH:.0f}, cylinder {p.JX:.0f} kg m^2")
    need = np.median(k) * p.TILT * p.AXIS_Z * p.RPM
    print(
        f"flight wants roll inertia over rotor inertia of {need:.0f}, the cylinder has {p.JX / p.ROTOR_INERTIA:.0f}"
    )

    stored = p.AXIS_Z * p.ROTOR_INERTIA * p.RPM * speed
    impulse = np.abs(step) / ARCSEC * p.TILT * stored
    for name, torque in (("geometry", p.ROLL_JET), ("primer", 1.9)):
        ms = np.percentile(1000 * impulse / torque, [5, 50, 95])
        print(f"time a jet pair must fire, {name} {torque} N m: {ms.round(1)} ms")


if __name__ == "__main__":
    main()
