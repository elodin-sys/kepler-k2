"""Fit the sunlight model on the first half of campaign 5, check it on the second.

    python -m evidence.fit_sun

Two fits are printed. The first is the one written down in FINAL_TEST.md. It failed,
so the second leaves roll out and fits the Z torque alone.
"""

import numpy as np
from scipy.optimize import least_squares

import params as p
from evidence.sun_record import HALF, sun_at, table
from sunlight import Fit, torque

# Spread between neighbouring stretches, N m. Sets how much each signal counts.
Z_SPREAD, ROLL_SPREAD = 1e-6, 15e-9


def predict(mjd, fit):
    """Z torque and roll torque at each time."""
    sun, far = sun_at(mjd)
    t = np.array([torque(s, r, fit) for s, r in zip(sun, far)])
    return t[:, 2], t[:, 0] - p.TILT * t[:, 1]


def fit_both(mjd, z, roll):
    def miss(v):
        a, b = predict(mjd, Fit(*v))
        return np.r_[(a - z) / Z_SPREAD, (b - roll) / ROLL_SPREAD]

    limits = ([0, 0, -0.5], [1, 3, 0.5])
    return Fit(*least_squares(miss, [0.2, 1.2, 0.0], bounds=limits, x_scale=[0.1, 0.1, 0.01]).x)


def fit_z(mjd, z):
    """Z torque hardly depends on the side offset, so that stays at zero."""

    def miss(v):
        return (predict(mjd, Fit(*v, 0.0))[0] - z) / Z_SPREAD

    return Fit(*least_squares(miss, [0.2, 1.2], bounds=([0, 0], [1, 3])).x, 0.0)


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


def elevation(mjd):
    """Sun angle from +Y towards the back of the telescope, degrees."""
    s = sun_at(mjd)[0]
    return np.degrees(np.arctan2(-s[:, 0], s[:, 1]))


def peak(mjd, z):
    """Sun angle where the Z torque is largest, from a smooth curve."""
    e = elevation(mjd)
    grid = np.linspace(e.min(), e.max(), 2000)
    return grid[np.argmax(np.abs(np.polyval(np.polyfit(e, z, 4), grid)))]


def report(mjd, z, roll, fit):
    model_z, model_roll = predict(mjd, fit)
    first = mjd < HALF
    # the first round used constants from these two days
    old = (mjd >= 57160) & (mjd < 57162)
    print(
        f"  reflectivity {fit.shine:.3f}, centre of mass {fit.along:.3f} m along"
        f" and {fit.side * 1000:.1f} mm to the side"
    )
    for name, m in (("fitted", first), ("held out", ~first)):
        for what, scale, unit, flight, model in (
            ("Z", 1e6, "1e-6 N m", z, model_z),
            ("roll", 1e9, "1e-9 N m", roll, model_roll),
        ):
            print(
                f"  {name:8} {what:4} torque, rms miss: model {scale * rms((flight - model)[m]):6.2f}"
                f"  old constant {scale * rms(flight[m] - flight[old].mean()):6.2f}"
                f"  nothing {scale * rms(flight[m]):6.2f}  ({unit})"
            )
        print(f"  {name:8} roll sign right {100 * np.mean(roll[m] * model_roll[m] > 0):.0f} %")
    print(
        f"  Z largest at Sun angle: flight {peak(mjd, z):.1f}, model {peak(mjd, model_z):.1f} deg"
    )


def main():
    mjd, z, roll = table()
    first = mjd < HALF
    print(f"{first.sum()} stretches fitted, {(~first).sum()} held out")
    both = fit_both(mjd[first], z[first], roll[first])
    print("Z and roll together, as planned")
    report(mjd, z, roll, both)
    alone = fit_z(mjd[first], z[first])
    print("Z alone, added after the planned fit failed")
    report(mjd, z, roll, alone)

    print("roll torque for a Sun direction 0.1 degree further towards Z, 1e-9 N m")
    for day in (57145.0, 57175.0, 57205.0):
        sun, far = (v[0] for v in sun_at(np.array([day])))
        turned = sun + np.array([0, 0, np.radians(0.1)])
        a, b = (torque(s, far, alone) for s in (sun, turned))
        print(f"  day {day:.0f}: {1e9 * ((b - a)[0] - p.TILT * (b - a)[1]):.0f}")

    print("if the rotor inertia were 20 % larger")
    heavy = fit_z(mjd[first], 1.2 * z[first])
    miss = 1.2 * z - predict(mjd, heavy)[0]
    print(
        f"  reflectivity {heavy.shine:.3f}, along {heavy.along:.3f} m,"
        f" held out miss {1e6 * rms(miss[~first]):.2f} (1e-6 N m)"
    )
    print("  day    Sun   Z flight  model   roll flight  model")
    model_z, model_roll = predict(mjd, alone)
    angle = elevation(mjd)
    for d in range(57139, 57214, 5):
        m = (mjd >= d) & (mjd < d + 5)
        print(
            f"{d} {angle[m].mean():6.1f}  {1e6 * z[m].mean():8.1f} {1e6 * model_z[m].mean():6.1f}"
            f"  {1e9 * roll[m].mean():10.0f} {1e9 * model_roll[m].mean():6.0f}"
        )


if __name__ == "__main__":
    main()
