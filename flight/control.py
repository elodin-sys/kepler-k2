"""Wheel torque for Y and Z, and the roll arithmetic.

Two wheels cannot push along one direction, which lies close to the telescope
axis. Their stored spin resists roll like a brake instead, so a thruster pulse
moves roll by impulse / (TILT * bias) and sunlight makes it creep.
"""

import numpy as np

import params as p
from flight.estimator import cross_matrix

AXES = p.wheel_axes()
WEAK = np.array([1.0, -p.TILT, 0.0])  # the wheels cannot push this way
YZ_INVERSE = np.linalg.inv(AXES[1:])
W0 = 2 * np.pi * p.BANDWIDTH_HZ
MAX_ERROR = 30.0  # arcsec, limits the slew rate when far away


def bias(wheel_speed):
    """Stored momentum along Z, N m s."""
    return float(AXES[2] @ wheel_speed) * p.ROTOR_INERTIA


def wheels(est, wheel_speed, unload):
    """unload is torque the thrusters are putting in on purpose, N m."""
    error = np.clip(est.error, -MAX_ERROR, MAX_ERROR) / p.ARCSEC
    rate = est.rate / p.ARCSEC
    want = -p.INERTIA * (W0**2 * error + 2 * p.DAMPING * W0 * rate)
    stored = AXES @ (p.ROTOR_INERTIA * wheel_speed)
    want += cross_matrix(rate) @ stored - est.torque - unload
    motor = -YZ_INVERSE @ want[1:]
    return motor / max(1.0, np.abs(motor).max() / p.WHEEL_TORQUE_MAX)


def lead(wheel_speed):
    """Turns body rates into the roll still to come. Momentum along WEAK is the
    part the wheels cannot change, and it ends up as roll angle."""
    return WEAK * p.INERTIA / (p.TILT * bias(wheel_speed))


def rest_roll(est, wheel_speed):
    """Roll once the present motion has died away, arcsec."""
    return est.error[0] + lead(wheel_speed) @ est.rate


def rest_sigma(est, wheel_speed):
    pick = np.concatenate([[1.0, 0.0, 0.0], lead(wheel_speed)])
    return np.sqrt(pick @ est.P[:6, :6] @ pick)


def roll_torque(est):
    """The mix of X and Y torque that drives roll, N m. The stars cannot tell
    the two apart, so est.torque[0] alone means nothing."""
    return WEAK @ est.torque


def drift_rate(est, wheel_speed):
    """arcsec/s"""
    return roll_torque(est) / (p.TILT * bias(wheel_speed)) * p.ARCSEC


def roll_pulse(change, wheel_speed):
    """On time in ms, signed, for a wanted change in resting roll (arcsec)."""
    ms = change / p.ARCSEC * p.TILT * bias(wheel_speed) / p.ROLL_JET * 1000
    if abs(ms) < 0.5 * p.JET_MIN_MS:
        return 0.0
    return float(np.sign(ms) * np.clip(abs(ms), p.JET_MIN_MS, p.JET_MAX_MS))
