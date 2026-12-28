"""What the sky and the spacecraft are like at the start of each campaign.

The flight program only gets the guide star positions from here (optics.py).
"""

from dataclasses import dataclass
from datetime import UTC, datetime

import params as p


@dataclass
class Campaign:
    begin: datetime
    mjd: float
    wheels: tuple  # rpm at the start, flight record [S]
    guide_noise: tuple  # guide pixels, from the one hour burst [F]
    # Roll torque measured in flight, hours and 1e-9 N m. sunlight.py cannot predict
    # it, see FINAL_TEST.md. None means it has not been measured.
    roll_torque: tuple | None


CAMPAIGNS = {
    5: Campaign(
        begin=datetime(2015, 5, 18, tzinfo=UTC),
        mjd=57160.0,
        wheels=(3375.0, -3575.0),
        guide_noise=tuple(p.GUIDE_NOISE),
        # quiet stretches from evidence/sun_record.py
        roll_torque=(
            (5.9, 11.8, 17.6, 23.5, 29.4, 35.3, 41.2, 47.1)
            + (53.0, 58.8, 64.7, 70.6, 76.5, 82.4, 88.3, 94.2),
            (-50.4, -44.6, -58.3, -54.3, -46.8, -46.0, -55.3, -50.9)
            + (-36.2, -65.3, -8.5, -38.3, -31.5, -39.0, -48.1, -39.1),
        ),
    ),
    18: Campaign(
        begin=datetime(2018, 6, 1, tzinfo=UTC),
        mjd=58270.0,
        wheels=(3442.0, -3627.0),
        guide_noise=(0.0129, 0.0207, 0.0970, 0.0403),
        roll_torque=None,
    ),
}
