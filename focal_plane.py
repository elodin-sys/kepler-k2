"""Where a star lands on Kepler's focal plane.

The frames follow each other: sky, body, camera, pixel. The sky axes are the commanded
attitude, as in plant.py, so a star's place in them is fixed for a whole campaign. The
picture is what one sees looking out along +X with +Z up: u grows to the right (-Y) and
v grows down (-Z), both in science pixels from the middle.

This is an ideal pinhole. It leaves out lens distortion, the gaps between the CCDs and the
13 degrees between the spacecraft axes and the CCD rows.
"""

import numpy as np

import params as p

FOCAL_LENGTH = 1399.20  # mm, Kepler Instrument Handbook 3.1 [S]
PIXEL_SIZE = 0.027  # mm, Kepler Instrument Handbook table 7 [S]
FOCAL_PIXELS = FOCAL_LENGTH / PIXEL_SIZE
FIELD = 16.1  # degrees across, Kepler Instrument Handbook table 3 [S]

BORESIGHT = np.array([1.0, 0.0, 0.0])


def project(star, q, xp=np):
    """Pixel (u, v) of a star for attitude quaternion q (x, y, z, w).

    star is a unit vector, or several in rows, that must lie in front of the telescope.
    """
    star = xp.asarray(star)
    v, w = -q[:3], q[3]  # inverse rotation, sky to body
    seen = star + 2 * xp.cross(v, xp.cross(v, star) + w * star)
    right, down = -seen[..., 1], -seen[..., 2]
    return FOCAL_PIXELS * xp.stack([right, down], axis=-1) / seen[..., :1]


def edge_shift(error, xp=np):
    """Largest shift in pixels, 8 degrees out, for a pointing error in arcsec."""
    roll = xp.abs(error[0]) * np.sin(p.EDGE_RADIUS)
    return (roll + xp.hypot(error[1], error[2])) / p.PIXEL
