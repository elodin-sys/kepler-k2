import numpy as np
import pytest

import params as p
import thrusters
from sunlight import FITTED

TORQUES = thrusters.torques(FITTED.along)


def test_directions_are_unit_vectors():
    assert np.linalg.norm(thrusters.JETS[:, 2:], axis=1) == pytest.approx(1, abs=5e-3)


def test_jets_hardly_turn_roll():
    """They all push almost through the telescope axis."""
    assert np.abs(TORQUES[:, 0]).max() < 0.03
    assert np.abs(TORQUES[:, 2]).min() > 0.5
    assert 2 * np.abs(TORQUES[:, 0]).mean() == pytest.approx(p.ROLL_JET, abs=1e-3)


def test_some_pairs_turn_roll_alone():
    """Ball picked pairs whose other torques cancel. Both directions must exist."""
    pure = [v for _, _, v, _ in thrusters.pairs(FITTED.along, p.TILT) if np.hypot(*v[1:]) < 0.01]
    assert min(v[0] for v in pure) < -0.02 and max(v[0] for v in pure) > 0.02


def test_refill_pair_matches_the_simulation():
    assert TORQUES[6] + TORQUES[7] == pytest.approx([0.013, 0, p.SPIN_JET[2]], abs=0.04)


def test_a_typical_correction_needs_a_typical_pulse():
    """24 arcsec at 7500 rpm. NASA gives 20 to 100 ms as the usual range."""
    stored = p.AXIS_Z * p.ROTOR_INERTIA * 7500 * p.RPM
    ms = 1000 * 24 / p.ARCSEC * p.TILT * stored / p.ROLL_JET
    assert p.JET_MIN_MS < ms < p.JET_MAX_MS
