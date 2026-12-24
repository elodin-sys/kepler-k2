"""Light collected from a science star as the pointing moves.

The star is a round Gaussian spot and the light is what falls on the pixels
that K2 summed for it. The width was fitted to campaign 5 (evidence/light.py).
"""

import json
from math import sqrt
from pathlib import Path

import numpy as np
from scipy.special import erf

import params as p

BOOK = json.loads((Path(__file__).parent / "stars.json").read_text())


class ScienceStar:
    def __init__(self, campaign, name, width=p.SPOT_WIDTH):
        star = BOOK[str(campaign)]["science"][name]
        self.pixels = np.array(star["pixels"])
        self.place = np.array(star["place"])
        self.shift = np.array(star["shift"])
        self.width = width * sqrt(2)
        self.full = 1.0
        self.full = float(self.light(np.zeros(3)))

    def light(self, error):
        """Light for pointing error in arcsec, over the light at zero error."""
        gap = self.pixels - (self.place + np.asarray(error) @ self.shift.T)[..., None, :]
        part = 0.5 * (erf((gap + 0.5) / self.width) - erf((gap - 0.5) / self.width))
        return part.prod(axis=-1).sum(axis=-1) / self.full
