"""Compare a saved prediction with the four day flight record.

python -m evidence.compare 18
"""

import json
import sys
from pathlib import Path

import numpy as np

from evidence.records import WINDOW
from evidence.sun_record import table

Z_LIMIT, ROLL_LIMIT = 0.10, 2.0  # FINAL_TEST.md


def main(c):
    guess = json.loads(Path(f"prediction_c{c}.json").read_text())
    mjd, z, roll = table(f"c{c}", WINDOW[c])
    hours = 24 * (mjd - WINDOW[c][0])
    model_z, model_roll = (
        np.interp(hours, guess["hours"], guess[k]) for k in ("z_torque", "roll_torque")
    )
    print("hours  Z flight  model, 1e-6 N m   roll flight  model, 1e-9 N m")
    for row in zip(hours, 1e6 * z, 1e6 * model_z, 1e9 * roll, 1e9 * model_roll):
        print("{:5.1f} {:9.1f} {:6.1f} {:19.1f} {:7.1f}".format(*row))
    miss = model_z.mean() / z.mean() - 1
    ratio = model_roll.mean() / roll.mean()
    print(
        f"mean Z {1e6 * z.mean():.2f}, model {1e6 * model_z.mean():.2f}, off by {100 * miss:+.1f} %:",
        "met" if abs(miss) <= Z_LIMIT else "not met",
    )
    print(
        f"mean roll {1e9 * roll.mean():.1f}, model {1e9 * model_roll.mean():.1f}, ratio {ratio:.2f}:",
        "met" if 1 / ROLL_LIMIT <= ratio <= ROLL_LIMIT else "not met",
    )


if __name__ == "__main__":
    main(int(sys.argv[1]))
