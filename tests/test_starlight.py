import numpy as np
import pytest

import optics
import params as p
from evidence.records import DATA
from starlight import BOOK, ScienceStar


def test_edge_star_suffers_more_from_roll():
    centre, edge = (ScienceStar(5, n) for n in ("centre", "edge"))
    roll = np.array([25.0, 0.0, 0.0])
    assert abs(1 - edge.light(roll)) > 20 * abs(1 - centre.light(roll))


def test_wide_aperture_catches_everything():
    star = ScienceStar(5, "edge")
    c, r = np.meshgrid(np.arange(-8, 9), np.arange(-8, 9))
    star.pixels = star.place + np.stack([c.ravel(), r.ravel()], axis=1)
    star.full = 1.0
    assert star.light(np.array([20.0, 1.0, -1.0])) == pytest.approx(1, abs=1e-9)


def test_guide_apertures_moved_as_recorded():
    """The primer lists where each guide aperture sat in both campaigns."""
    old, new = (np.array(BOOK[c]["guides"]) for c in ("5", "18"))
    moved = np.linalg.norm(new - old, axis=1) * p.ARCSEC / p.GUIDE_PIXEL
    recorded = np.hypot([28, 31, 19, 22], [19, 27, 21, 30])
    assert np.abs(moved - recorded).max() < 1
    assert optics.STARS == pytest.approx(old)


@pytest.mark.skipif(not (DATA / "c5_ADATTERRX.bin").exists(), reason="run evidence/fetch.py first")
def test_pointing_explains_the_recorded_light():
    from evidence.light import compare

    flight, model = compare(5, "edge")
    assert np.corrcoef(flight, model)[0, 1] > 0.98
    assert np.std(flight - model) < 0.3 * np.std(flight)


@pytest.mark.skipif(not (DATA / "c5_ADATTERRX.bin").exists(), reason="run evidence/fetch.py first")
def test_campaign_settings_come_from_the_record():
    from campaigns import CAMPAIGNS
    from evidence.fit_campaign import z_torque
    from evidence.records import wheel_speeds

    for number, sky in CAMPAIGNS.items():
        w = wheel_speeds(number)
        assert sky.wheels == pytest.approx((w["rw1"][:5].mean(), w["rw3"][:5].mean()), abs=1)
        assert sky.z_torque == pytest.approx(z_torque(number), rel=0.03)
