"""Guide camera and star tracker. This is all the flight program can see."""

from dataclasses import dataclass

import numpy as np

import optics
import params as p
from link import Sensors


@dataclass
class StarFault:
    """Trouble with one guide star between two times, in hours."""

    star: int
    start: float
    stop: float
    brightness: float = 1.0
    shift: float = 0.0  # guide pixels


class Detectors:
    def __init__(self, seed, faults=(), noise=1.0, offset=1.0):
        self.rng = np.random.default_rng(seed)
        self.faults = faults
        self.noise = noise
        self.offset = offset * p.TRACKER_OFFSET

    def read(self, frame, q, wheel_speed):
        hours = frame * p.GUIDE_PERIOD / 3600
        x, y = optics.centroids(q)
        light = np.ones(4)
        for f in self.faults:
            if f.start <= hours < f.stop:
                light[f.star] *= f.brightness
                x[f.star] += f.shift
        half = p.GUIDE_APERTURE / 2
        light[(np.abs(x) > half) | (np.abs(y) > half)] = 0.0

        draw = self.rng.standard_normal(15)
        # fewer photons, larger scatter
        sigma = self.noise * p.GUIDE_NOISE / np.sqrt(np.maximum(light, 0.01))
        x += sigma * draw[:4]
        y += sigma * draw[4:8]
        dark = light < 0.05
        x[dark] = y[dark] = 0.0
        light *= 1 + 0.01 * draw[8:12]

        fresh = frame % p.TRACKER_EVERY == 0
        error = 2 * np.sign(q[3]) * q[:3] * p.ARCSEC
        tracker = error + self.offset + p.TRACKER_NOISE * draw[12:]
        return Sensors(frame, x, y, light, float(fresh), tracker * fresh, wheel_speed)
