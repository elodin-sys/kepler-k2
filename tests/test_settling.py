import pytest

import params as p
from evidence.records import DATA


@pytest.mark.skipif(
    not (DATA / "c5_full_ADATTERRX.bin").exists(), reason="run evidence/fetch.py first"
)
def test_flight_settles_inside_the_range_the_geometry_allows():
    from evidence.roll_settling import JX_LOW, measured, predicted_time

    tau, _, speed = measured()
    assert len(tau) > 50
    inside = (tau > predicted_time(speed, JX_LOW)) & (tau < predicted_time(speed, p.JX))
    assert inside.mean() > 0.8
