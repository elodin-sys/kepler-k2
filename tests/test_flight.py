import re
from pathlib import Path

import numpy as np
import pytest

import optics
import params as p
from detectors import Detectors, StarFault
from flight import control, roll
from flight.estimator import Estimator
from flight.modes import FlightProgram, Mode
from link import Command, Sensors

SPIN = np.array([3500.0, -3600.0]) * p.RPM


def turned(x, y, z):
    half = 0.5 * np.array([x, y, z]) / p.ARCSEC
    return np.append(half, np.sqrt(1 - half @ half))


def watch(est, detectors, q, frames, start=0):
    """Feed star readings of a body that stands still."""
    counts = []
    for k in range(start, start + frames):
        est.P[:3, :3] += 1e-6 * np.eye(3)
        counts.append(est.use_stars(detectors.read(k, q, SPIN)))
    return counts


def test_packets_survive_the_trip():
    s = Sensors(7, *np.arange(12.0).reshape(3, 4), 1.0, np.arange(3.0), SPIN)
    back = Sensors.unpack(s.pack())
    assert back.frame == 7 and np.array_equal(back.wheel_speed, SPIN)
    assert np.array_equal(back.brightness, s.brightness)
    c = Command(7, 0.1, -0.1, 20.0, mode=1.0)
    assert Command.unpack(c.pack()) == c


def test_clocks_are_whole_guide_periods():
    frame = (p.EXPOSE + p.READOUT) * p.GUIDE_PERIOD
    assert frame == pytest.approx(6.01980290327 + 0.518948526144, abs=1e-9)
    assert pytest.approx(p.LONG_CADENCE, abs=1e-6) == p.CADENCE_TICKS * p.GUIDE_PERIOD


def test_noiseless_stars_give_the_attitude_back():
    error = np.array([25.0, -6.0, 4.0])
    d = Detectors(0, noise=0.0)
    s = d.read(1, turned(*error), SPIN)
    fix = Estimator().star_fix(s)
    # the straight line optics must be good to 0.05 guide pixel
    assert np.abs(optics.SENSITIVITY @ (fix - error)).max() < 0.05


def test_one_star_cannot_see_rotation_about_itself():
    h = optics.SENSITIVITY[[0, 4]]
    assert np.linalg.matrix_rank(h, tol=1e-6) == 2
    assert np.abs(h @ p.GUIDE_STARS[0]).max() < 1e-12
    assert np.linalg.matrix_rank(optics.SENSITIVITY, tol=1e-6) == 3


@pytest.mark.parametrize("fault", [{"brightness": 0.0}, {"brightness": 0.3}, {"shift": 3.0}])
def test_a_bad_star_is_left_out(fault):
    q = turned(5.0, 0.3, -0.2)
    est = Estimator()
    good = Detectors(3)
    est.restart(est.star_fix(good.read(0, q, SPIN)))
    assert np.mean(watch(est, good, q, 200)) > 3.9
    counts = watch(est, Detectors(4, [StarFault(1, 0.0, 9.0, **fault)]), q, 300)
    assert max(counts) == 3
    assert np.abs(est.error - [5.0, 0.3, -0.2]).max() < 0.3


def test_bad_star_during_search_does_not_spoil_the_fix():
    d = Detectors(5, [StarFault(2, 0.0, 9.0, shift=4.0)])
    fix = Estimator().star_fix(d.read(1, turned(10.0, 2.0, -3.0), SPIN))
    assert np.abs(fix - [10.0, 2.0, -3.0]).max() < 4.0


def test_rejected_stars_do_not_reduce_doubt():
    est = Estimator()
    q = turned(0, 0, 0)
    est.restart(est.star_fix(Detectors(1).read(0, q, SPIN)))
    before = est.P.copy()
    dark = Detectors(1, [StarFault(i, 0.0, 9.0, brightness=0.0) for i in range(4)])
    assert est.use_stars(dark.read(1, q, SPIN)) == 0
    assert np.array_equal(est.P, before)


def test_wheels_leave_the_weak_direction_alone():
    assert np.abs(control.WEAK @ p.wheel_axes()).max() < 1e-12


def test_policy_skips_when_drift_fits():
    slow, fast = 0.5 / 3600, -2.0 / 3600
    assert roll.predictive(5.0, slow) is None
    target = roll.predictive(-20.0, fast)
    assert 0 < target <= roll.LIMIT
    assert abs(target + fast * roll.PERIOD) <= roll.LIMIT
    assert roll.fixed(0.0, fast) == pytest.approx(-fast * roll.PERIOD / 2)


def test_pulses_stay_inside_valve_limits():
    for change in (-500, -30, -9, 9, 30, 500):
        ms = control.roll_pulse(change, SPIN)
        assert p.JET_MIN_MS <= abs(ms) <= p.JET_MAX_MS and np.sign(ms) == np.sign(change)
    assert control.roll_pulse(1.0, SPIN) == 0


def test_losing_every_star_stops_science():
    program = FlightProgram()
    program.mode, program.on_stars = Mode.FINE, True
    program.est.restart(np.zeros(3))
    program.est.P[3:6, 3:6] = 0.01**2 * np.eye(3)
    q = turned(0, 0, 0)
    d = Detectors(1, [StarFault(i, 0.0, 9.0, brightness=0.0) for i in range(4)])
    replies = [program.step(d.read(k, q, SPIN)) for k in range(1, 40)]
    assert not any(r.science for r in replies)
    assert program.mode == Mode.RECOVER


def test_flight_program_cannot_reach_the_truth():
    """It may share constants and packet layouts, nothing that knows the answer."""
    allowed = {"argparse", "enum", "flight", "link", "numpy", "optics", "params", "socket"}
    hidden = ("SUN_ARM", "TRACKER_OFFSET", "TRACKER_NOISE")
    for file in Path(__file__).parent.parent.glob("flight/[!.]*.py"):
        text = file.read_text()
        found = set(re.findall(r"^(?:from|import) (\w+)", text, re.MULTILINE))
        assert found <= allowed, file
        assert not any(name in text for name in hidden), file
