"""Predict the torque from sunlight in one campaign, before looking at the flight.

    python predict.py 18

Uses the Sun's direction, the pointing from the K2 Handbook and the two numbers fitted
on campaign 5. It opens no flight record. evidence/compare.py does the comparison.
"""

import json
import sys

import numpy as np

import params as p
import sunlight
from campaigns import CAMPAIGNS

HOURS = np.arange(0.0, 97.0)


def predict(campaign):
    """Z torque and roll torque in N m, every hour."""
    path = sunlight.sun_path(campaign, CAMPAIGNS[campaign].mjd, HOURS)
    t = np.array([sunlight.torque(s, r, sunlight.FITTED) for s, r in zip(*path)])
    return t[:, 2], t[:, 0] - p.TILT * t[:, 1]


if __name__ == "__main__":
    c = int(sys.argv[1])
    z, roll = predict(c)
    print(f"campaign {c}: mean Z torque {z.mean():.3e}, mean roll torque {roll.mean():.3e} N m")
    out = {"hours": HOURS.tolist(), "z_torque": z.tolist(), "roll_torque": roll.tolist()}
    with open(f"prediction_c{c}.json", "w") as f:
        json.dump(out, f)
