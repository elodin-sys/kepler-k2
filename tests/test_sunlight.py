import numpy as np
import pytest

import params as p
import sunlight
from evidence.records import DATA
from sunlight import Fit, forces, torque

needs_data = pytest.mark.skipif(
    not (DATA / "c5_full_AttitudeErrors.bin").exists(), reason="run evidence/fetch.py first"
)


def one_plate(monkeypatch, normal, place=(0, 0, 0)):
    monkeypatch.setattr(sunlight, "AREA", np.array([10.2]))
    monkeypatch.setattr(sunlight, "NORMAL", np.array([normal], float))
    monkeypatch.setattr(sunlight, "PLACE", np.array([place], float))


def test_flat_plate_facing_the_sun(monkeypatch):
    one_plate(monkeypatch, (0, 1, 0))
    sun = np.array([0.0, 1.0, 0.0])
    black, mirror = (forces(sun, 1.0, shine)[0] for shine in (0.0, 1.0))
    # primer: 46.3 micronewton on 10.2 m^2 of black plate, twice that on a mirror
    assert black == pytest.approx([0, -46.3e-6, 0], abs=0.05e-6)
    assert mirror == pytest.approx(2 * black)


def test_mirror_pushes_along_its_normal_and_black_along_the_light(monkeypatch):
    one_plate(monkeypatch, (0, 1, 0))
    sun = np.array([0.6, 0.8, 0.0])
    full = p.solar_pressure(1.0) * 10.2
    assert forces(sun, 1.0, 0.0)[0] == pytest.approx(-full * 0.8 * sun)
    assert forces(sun, 1.0, 1.0)[0] == pytest.approx([0, -2 * full * 0.64, 0])


def test_no_push_from_behind(monkeypatch):
    one_plate(monkeypatch, (0, 1, 0))
    assert not forces(np.array([0.0, -1.0, 0.0]), 1.0, 0.5).any()


def test_torque_changes_sign_with_the_arm(monkeypatch):
    one_plate(monkeypatch, (0, 1, 0), place=(1, 0, 0))
    sun = np.array([0.0, 1.0, 0.0])
    near, far = torque(sun, 1.0, Fit(0.0, 0.0, 0.0)), torque(sun, 1.0, Fit(0.0, 2.0, 0.0))
    assert near == pytest.approx([0, 0, -46.3e-6], abs=0.05e-6)
    assert far == pytest.approx(-near)


def test_sun_over_the_ridge_gives_no_roll():
    for angle in (-0.5, 0.0, 0.6):
        t = torque(np.array([-np.sin(angle), np.cos(angle), 0.0]), 1.0, Fit(0.4, 1.0, 0.0))
        assert np.abs(t[:2]).max() < 1e-18


@needs_data
def test_sun_direction_matches_the_primer():
    from evidence.sun_record import sun_at

    sun, far = sun_at(np.array([57160.0]))
    assert far[0] == pytest.approx(1.023909, abs=1e-6)
    assert sun[0] == pytest.approx([-0.358917, 0.933369, -0.000685], abs=2e-6)


@needs_data
def test_first_half_predicts_z_torque_in_the_second():
    from evidence.fit_sun import fit_z, predict, rms
    from evidence.sun_record import HALF, table

    mjd, z, _ = table()
    first = mjd < HALF
    fit = fit_z(mjd[first], z[first])
    miss = predict(mjd, fit)[0] - z
    assert 0 < fit.shine < 1
    assert rms(miss[~first]) < 1e-6
