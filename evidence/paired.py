"""Skip or fire against the fixed schedule, on pairs that share everything else.

python sweep.py sweep results.json
python -m evidence.paired results.json
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import t as student

MEASURES = {
    "fuel_g": "fuel, g",
    "good_after_lock": "good exposures, %",
    "good": "good exposures, number",
    "edge_mean_px": "mean shift at the edge, pixel",
    "tweaks": "roll corrections",
}


def interval(d, level=0.95):
    """Mean of the differences and half the width of its confidence interval."""
    d = np.asarray(d, float)
    half = student.ppf(0.5 + level / 2, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d))
    return d.mean(), half


def pairs(runs):
    book = {}
    for r in runs:
        s = r["settings"]
        book.setdefault((s["K2_DRAW"], s["K2_SEED"]), {})[s["K2_POLICY"]] = r
    whole = [b for b in book.values() if len(b) == 2 and not any("failed" in r for r in b.values())]
    return whole, len(book)


def main(path):
    whole, asked = pairs(json.loads(Path(path).read_text()))
    print(f"{len(whole)} whole pairs of {asked}. Skip or fire minus fixed, 95 % interval")
    for key, name in MEASURES.items():
        d = [b["predictive"][key] - b["fixed"][key] for b in whole]
        mean, half = interval(d)
        print(f"{name:32s}{mean:9.3f} +- {half:.3f}   from {min(d):.3f} to {max(d):.3f}")
    lost = {k: sum(b[k]["recoveries"] for b in whole) for k in ("predictive", "fixed")}
    print(f"times the guide stars were lost: {lost}")


if __name__ == "__main__":
    main(sys.argv[1])
