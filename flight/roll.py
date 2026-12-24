"""Fire or skip? Asked once every twelve long cadences."""

import numpy as np

import params as p

# Largest roll allowed between corrections, arcsec: 0.9 pixel at the edge of the
# field [A]. Flight ran between about -26 and +20.
LIMIT = 0.9 * p.PIXEL / np.sin(p.EDGE_RADIUS)
PERIOD = p.WINDOW_TICKS * p.GUIDE_PERIOD


def predictive(roll, rate):
    """Skip if the drift stays inside the limit until the next chance. If not,
    start far enough on the other side to last as many periods as possible."""
    drift = rate * PERIOD
    if max(abs(roll), abs(roll + drift)) <= LIMIT:
        return None
    periods = np.clip(np.floor(2 * LIMIT / max(abs(drift), 1e-9)), 1, 4)
    return -drift * periods / 2


def fixed(roll, rate):
    """Correct every time, centred on the next period."""
    return -rate * PERIOD / 2


POLICIES = {"predictive": predictive, "fixed": fixed}
