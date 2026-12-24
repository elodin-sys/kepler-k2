"""Where the guide stars land for a small attitude error.

Each star gets its own pair of axes on the detector: x around the telescope
axis, y away from it. The real modules are rotated differently, which would
relabel the pixels but not change what can be measured.
"""

import json
import os
from pathlib import Path

import numpy as np

import params as p

CAMPAIGN = os.environ.get("K2_CAMPAIGN", "5")
_book = json.loads((Path(__file__).parent / "stars.json").read_text())
STARS = np.array(_book[CAMPAIGN]["guides"])
X_AXES = np.cross([1.0, 0.0, 0.0], STARS)
X_AXES /= np.linalg.norm(X_AXES, axis=1, keepdims=True)
Y_AXES = np.cross(STARS, X_AXES)

# Pixels per arcsec of attitude error. The first four rows are x, the rest y.
SENSITIVITY = np.vstack([np.cross(X_AXES, STARS), np.cross(Y_AXES, STARS)]) / p.GUIDE_PIXEL


def centroids(q):
    """Star positions in guide pixels for attitude quaternion q (x, y, z, w)."""
    v, w = -q[:3], q[3]  # inverse rotation, sky to body
    seen = STARS + 2 * np.cross(v, np.cross(v, STARS) + w * STARS)
    depth = np.einsum("ij,ij->i", seen, STARS)
    scale = p.ARCSEC / p.GUIDE_PIXEL / depth
    return (
        np.einsum("ij,ij->i", seen, X_AXES) * scale,
        np.einsum("ij,ij->i", seen, Y_AXES) * scale,
    )
