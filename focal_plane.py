"""Where a star lands on Kepler's focal plane.

The frames follow each other: sky, body, camera, pixel. The sky axes are the commanded
attitude, as in plant.py, so a star's place in them is fixed for a whole campaign. The
picture is what one sees looking out along +X with +Z up: u grows to the right (-Y) and
v grows down (-Z), both in science pixels from the middle.

This is an ideal pinhole. It leaves out lens distortion, the gaps between the CCDs and the
13 degrees between the spacecraft axes and the CCD rows.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import optics
import params as p

FOCAL_LENGTH = 1399.20  # mm, Kepler Instrument Handbook 3.1 [S]
PIXEL_SIZE = 0.027  # mm, Kepler Instrument Handbook table 7 [S]
FOCAL_PIXELS = FOCAL_LENGTH / PIXEL_SIZE
FIELD = 16.1  # degrees across, Kepler Instrument Handbook table 3 [S]

# How far K2 let stars at the edge wander from their places for 95 % of a campaign, Van Cleve
# et al. 2016, PASP 128, 075002. It describes what was achieved, it was not a requirement.
TOLERANCE = 1.4  # science pixels

BORESIGHT = np.array([1.0, 0.0, 0.0])
STRAIGHT = np.eye(3)


def project(star, q, camera=STRAIGHT, xp=np):
    """Pixel (u, v) of a star for attitude quaternion q (x, y, z, w).

    star is a unit vector, or several in rows, that must lie in front of the camera. The
    columns of camera are its forward, left and up directions in the body.
    """
    star = xp.asarray(star)
    v, w = -q[:3], q[3]  # inverse rotation, sky to body
    seen = (star + 2 * xp.cross(v, xp.cross(v, star) + w * star)) @ camera
    right, down = -seen[..., 1], -seen[..., 2]
    return FOCAL_PIXELS * xp.stack([right, down], axis=-1) / seen[..., :1]


def edge_shift(error, xp=np):
    """Largest shift in pixels, 8 degrees out, for a pointing error in arcsec."""
    roll = xp.abs(error[0]) * np.sin(p.EDGE_RADIUS)
    return (roll + xp.hypot(error[1], error[2])) / p.PIXEL


def pushed(trail, now, xp=np):
    """The trail with a new position in front and the oldest one gone."""
    return xp.concatenate([now, trail[:-2]])


@dataclass
class View:
    """A square sensor camera that looks at one direction in the body."""

    name: str
    target: np.ndarray
    across: float  # science pixels
    side: int = 600  # image pixels

    @property
    def turn(self):
        """Pitch and yaw in degrees, the order in which sensor_camera applies them."""
        x, y, z = self.target
        return np.degrees([np.arctan2(-z, x), np.arcsin(y)])

    @property
    def axes(self):
        pitch, yaw = np.radians(self.turn)
        about_y = np.array(
            [[np.cos(pitch), 0, np.sin(pitch)], [0, 1, 0], [-np.sin(pitch), 0, np.cos(pitch)]]
        )
        about_z = np.array(
            [[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]]
        )
        return about_y @ about_z

    @property
    def fov(self):
        return 2 * np.degrees(np.arctan(self.across / 2 / FOCAL_PIXELS))

    @property
    def zoom(self):
        """Image pixels per science pixel."""
        return self.side / self.across

    def distance(self, place, xp=np):
        """Science pixels from the middle of the picture."""
        return xp.hypot(*(place - self.side / 2)) / self.zoom

    def image(self, star, q, xp=np):
        """Where a star shows up in the picture, in image pixels from the top left."""
        return self.side / 2 + self.zoom * project(star, q, self.axes, xp)


GUIDE = optics.STARS[0]  # module 1, the one that Tycho-2 confirms to 0.1 arcsec
WHOLE = View("field", BORESIGHT, 2 * FOCAL_PIXELS * np.tan(np.radians(FIELD / 2)))
MIDDLE = View("middle", BORESIGHT, 6)
EDGE = View("edge", GUIDE, 3.2)  # closer, the star drifts only 0.3 pixels between firings

_book = json.loads((Path(__file__).parent / "field.json").read_text())[optics.CAMPAIGN]
STARS = np.array(_book)[:, :3]
MAGNITUDES = np.array(_book)[:, 3]
