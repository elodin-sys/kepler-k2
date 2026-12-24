"""What the sky and the sunlight are like in each campaign.

The flight program only gets the guide star positions from here (optics.py).
"""

from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

import params as p


@dataclass
class Campaign:
    begin: datetime
    wheels: tuple  # rpm at the start, flight record [S]
    z_torque: float  # N m, from the wheel record [F]
    roll_torque: tuple  # hours and N m, straight lines in between
    guide_noise: tuple  # guide pixels, from the one hour burst [F]


_hours = np.arange(0.0, 97.0)
_P5 = p.solar_pressure(p.SUN_RANGE_AU[5])

CAMPAIGNS = {
    5: Campaign(
        begin=datetime(2015, 5, 18, tzinfo=UTC),
        wheels=(3375.0, -3575.0),
        z_torque=_P5 * p.SUN_ARM[2],
        # the fitted mean with a 30 percent swing over two days, about the
        # spread between quiet stretches [A]
        roll_torque=(
            _hours,
            _P5 * p.SUN_ARM[0] * (1 + 0.3 * np.sin(2 * np.pi * _hours / 48)),
        ),
        guide_noise=tuple(p.GUIDE_NOISE),
    ),
}
