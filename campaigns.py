"""What the sky and the spacecraft are like at the start of each campaign.

The flight program only gets the guide star positions from here (optics.py).
"""

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass
class Campaign:
    begin: datetime
    mjd: float
    wheels: tuple  # rpm at the start, flight record [S]
    # Roll torque measured in flight, hours and 1e-9 N m, played back because
    # sunlight.py cannot predict it. None means all torque is predicted.
    roll_torque: tuple | None


CAMPAIGNS = {
    5: Campaign(
        begin=datetime(2015, 5, 18, tzinfo=UTC),
        mjd=57160.0,
        wheels=(3375.0, -3575.0),
        # quiet stretches from evidence/sun_record.py
        roll_torque=(
            (1.5, 5.9, 11.8, 17.6, 23.5, 29.4, 35.3, 41.2, 47.1)
            + (53.0, 58.8, 64.7, 70.6, 76.5, 82.4, 88.3, 93.6),
            (-53.7, -50.4, -44.4, -47.5, -53.9, -46.8, -45.8, -55.3, -50.7)
            + (-36.2, -65.5, -32.4, -38.3, -31.5, -38.7, -48.1, -42.7),
        ),
    ),
    # Only the starting wheel speeds come from the campaign 18 record. Nothing here may
    # be measured from its torques, see FINAL_TEST.md.
    18: Campaign(
        begin=datetime(2018, 6, 1, tzinfo=UTC),
        mjd=58270.0,
        wheels=(3442.0, -3627.0),
        roll_torque=None,
    ),
}
