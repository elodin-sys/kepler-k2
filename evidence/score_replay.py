"""Compare a replay.py recording with flight, separately for the fitted half
and the held-out half.

    elodin-db export --format csv --flatten --output <csv dir> <db>
    python -m evidence.score_replay <csv dir>
"""

import csv
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

import params as p
from evidence.fit_roll import TRAIN_HOURS
from replay import CORRECTIONS, WHEEL_RESETS

START = datetime(2015, 5, 18)


def load(folder, name):
    with open(Path(folder) / f"{name}.csv") as f:
        rows = list(csv.reader(f))[1:]
    hours = [(datetime.fromisoformat(r[0]) - START).total_seconds() / 3600 for r in rows]
    return np.array(hours), np.array([[float(v) for v in r[1:]] for r in rows])


def hold(hours, at, values):
    """Last recorded value at each time. The database skips repeated values."""
    return values[np.maximum(np.searchsorted(at, hours, side="right") - 1, 0)]


def main(folder):
    hours, model = load(folder, "kepler.roll")
    flight = hold(hours, *load(folder, "flight.roll"))
    model_rpm = hold(hours, *load(folder, "kepler.wheel_rpm"))
    flight_rpm = hold(hours, *load(folder, "flight.wheel_rpm"))
    model, flight = model[:, 0], flight[:, 0]

    quiet = np.ones(len(hours), bool)
    for before, after in CORRECTIONS + WHEEL_RESETS:
        quiet &= (hours < before - 0.02) | (hours > after)
    to_px = np.sin(p.EDGE_RADIUS) / p.PIXEL
    for name, half in (("fitted", hours < TRAIN_HOURS), ("held out", hours >= TRAIN_HOURS)):
        m = quiet & half
        roll = model[m] - flight[m]
        speed = model_rpm[m] - flight_rpm[m]
        print(
            f"{name:8}  roll error rms {np.sqrt(np.mean(roll**2)):5.2f} arcsec"
            f" ({np.sqrt(np.mean(roll**2)) * to_px:.2f} px at the edge), worst {np.abs(roll).max():.1f};"
            f" flight roll spread {np.std(flight[m]):.2f}; wheel error rms"
            f" rw1 {np.sqrt(np.mean(speed[:, 0] ** 2)):.0f} rw3 {np.sqrt(np.mean(speed[:, 1] ** 2)):.0f} rpm"
        )

    print("change in roll over each quiet stretch, arcsec")
    print("  constant is the average drift of the fitted half, as a baseline")
    events = sorted(CORRECTIONS + WHEEL_RESETS)
    starts = [0.0] + [b for _, b in events]
    ends = [a for a, _ in events] + [hours[-1]]
    changes = []
    for a, b in zip(starts, ends):
        first = (hours >= a) & (hours < a + 0.1)
        last = (hours > b - 0.1) & (hours <= b)
        got, want = (np.median(x[last]) - np.median(x[first]) for x in (flight, model))
        changes.append((a, b, got, want))
    fitted = [c for c in changes if c[1] < TRAIN_HOURS]
    rate = sum(c[2] for c in fitted) / sum(c[1] - c[0] for c in fitted)
    for a, b, got, want in changes:
        print(
            f"  {a:5.1f}-{b:5.1f} h  flight {got:7.2f}  model {want:7.2f}"
            f"  constant {rate * (b - a):7.2f}{'' if b < TRAIN_HOURS else '  held out'}"
        )


if __name__ == "__main__":
    main(sys.argv[1])
