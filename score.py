"""Score a recorded run from the true attitude, which the flight program never sees.

elodin-db export --format parquet --flatten --output dbs/out dbs/two_days
python score.py dbs/out
"""

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

import params as p
from flight.modes import Mode

LIMIT = 1.4  # pixels at the edge, the primer's pass mark
EDGE = np.sin(p.EDGE_RADIUS) / p.PIXEL  # pixels per arcsec of roll


def load(folder, name):
    df = pl.read_parquet(Path(folder) / f"kepler.{name}.parquet")
    t = df["time"].cast(pl.Datetime("us")).cast(pl.Int64).to_numpy()
    return t, df.drop("time").to_numpy()


def table(folder):
    """All signals on the guide frame clock. The database skips repeats, so the
    last value is held."""
    t, error = load(folder, "pointing_error")
    out = {"t": (t - t[0]) / 1e6 / 3600, "error": error}
    for name in ("fsw", "jet_cmd", "fuel_used", "wheel_rpm"):
        ts, v = load(folder, name)
        out[name] = v[np.maximum(np.searchsorted(ts, t, side="right") - 1, 0)]
    return out


def exposures(science, moved):
    """Split into science frames: 58 guide periods of light, then readout.
    Returns whether each was usable and its largest shift."""
    n = len(moved) // (p.EXPOSE + p.READOUT)
    shape = (n, p.EXPOSE + p.READOUT)
    keep = n * (p.EXPOSE + p.READOUT)
    usable = science[:keep].reshape(shape)[:, : p.EXPOSE].all(axis=1)
    return usable, moved[:keep].reshape(shape)[:, : p.EXPOSE].max(axis=1)


def edge_motion(error):
    """Worst case shift in pixels of a star 8 degrees out."""
    return np.abs(error[:, 0]) * EDGE + np.hypot(error[:, 1], error[:, 2]) / p.PIXEL


def summary(r):
    mode = r["fsw"][:, 0].astype(int)
    moved = edge_motion(r["error"])
    usable, shift = exposures(r["fsw"][:, 1] > 0, moved)
    fired = (r["jet_cmd"] > 0).sum(axis=0)
    rpm = np.abs(r["wheel_rpm"])
    out = {
        "hours": r["t"][-1],
        "exposures": len(usable),
        "usable": usable.sum(),
        "good": (usable & (shift < LIMIT)).sum(),
        "fuel_g": r["fuel_used"][-1, 0],
        "roll_pulses": fired[0] + fired[1],
        "spin_pulses": fired[2] + fired[3],
        "rpm_low": rpm.min(),
        "rpm_high": rpm.max(),
        "recoveries": ((mode[1:] == Mode.RECOVER) & (mode[:-1] != Mode.RECOVER)).sum(),
        "tweaks": ((mode[1:] == Mode.TWEAK) & (mode[:-1] != Mode.TWEAK)).sum(),
    }
    if usable.any():
        science = r["fsw"][:, 1] > 0
        error = r["error"][science]
        first = np.argmax(usable)
        out |= {
            "first_min": 60 * r["t"][np.argmax(science)],
            "good_after_lock": 100 * (usable & (shift < LIMIT))[first:].mean(),
            "edge_worst_px": shift[usable].max(),
            "edge_mean_px": shift[usable].mean(),
            "roll_rms": np.sqrt(np.mean(error[:, 0] ** 2)),
            "y_rms": np.sqrt(np.mean(error[:, 1] ** 2)),
            "z_rms": np.sqrt(np.mean(error[:, 2] ** 2)),
            "roll_estimate_rms": np.sqrt(np.mean((r["fsw"][science, 2] - error[:, 0]) ** 2)),
        }
    return {k: float(v) for k, v in out.items()}


def timeline(r):
    mode = r["fsw"][:, 0].astype(int)
    change = np.flatnonzero(np.diff(mode)) + 1
    for a, b in zip(change, [*change[1:], len(mode)]):
        yield (
            f"{r['t'][a]:7.3f} h  {Mode(mode[a]).name:8s}"
            f"{(r['t'][b - 1] - r['t'][a]) * 60:7.1f} min"
            f"  roll {r['error'][a, 0]:7.2f} -> {r['error'][b - 1, 0]:7.2f}"
        )


if __name__ == "__main__":
    run = table(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(summary(run) | {"timeline": list(timeline(run))}))
        sys.exit()
    for name, value in summary(run).items():
        print(f"{name:18s}{value:12.3f}")
    print(*timeline(run), sep="\n")
