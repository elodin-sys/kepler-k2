"""Spacecraft numbers. See SOURCES.md for the full references.

[S] published, [F] fitted here to flight data, [A] assumed.
"""

import numpy as np

RPM = 2 * np.pi / 60
ARCSEC = np.degrees(1) * 3600

# Body. Mass and size from the launch press kit [S]. A uniform cylinder is [A]:
# no inertia tensor was published.
MASS = 1052.4
DIAMETER = 2.7
LENGTH = 4.7
JX = MASS * DIAMETER**2 / 8
JYZ = MASS * (3 * (DIAMETER / 2) ** 2 + LENGTH**2) / 12
INERTIA = np.array([JX, JYZ, JYZ])

# Rotor inertia from the 1996 Ithaco Type B table, momentum over speed. Kepler
# flew modified Type B wheels, so this is an analogue [A].
ROTOR_INERTIA = 3.25 / (1000 * RPM)
# Largest torque Kepler's wheels were normally allowed, Larson 2014 p. 6 [S]
WHEEL_TORQUE_MAX = 0.2

# How far the direction the wheels cannot push is tilted from X towards Y.
# Roll settles after a thruster pulse with time constant JX / (TILT * Hz).
# evidence/fit_roll.py measures it from the first two days of campaign 5 [F].
TILT = 1.143
AXIS_Z = np.sqrt(2 / 3)  # Z part of each wheel axis, primer [A]


def wheel_axes(tilt=TILT):
    """Unit spin axes of wheels 1 and 3, one per column."""
    y = np.sqrt((1 - AXIS_Z**2) / (1 + tilt**2))
    return np.array([[tilt * y, tilt * y], [y, y], [AXIS_Z, -AXIS_Z]])


AU = 1.495978707e11
SOLAR_FLUX = 1361.0  # W/m^2 at 1 AU, primer
LIGHT_SPEED = 299792458.0
SUN_RANGE_AU = {5: 1.023909, 18: 1.019406}  # JPL Horizons, epochs in SOURCES.md


def solar_pressure(range_au):
    return SOLAR_FLUX / LIGHT_SPEED / range_au**2


# Control bandwidth after campaign 3, K2 Handbook 2.1.4 [S]. Damping is [A].
BANDWIDTH_HZ = 0.05
DAMPING = 0.7

LONG_CADENCE = 270 * (58 * 0.1037897052288 + 0.518948526144)  # s, raw headers [S]
WINDOW_SPACING = 12 * LONG_CADENCE
PIXEL = 3.98  # arcsec per science pixel, K2 Handbook fig. 5 [S]
EDGE_RADIUS = np.radians(8.0)  # edge star used in KSCI-19150 fig. 3 [S]

# Sunlight torque as pressure times an area-arm product, m^3. Fitted on the
# first two days of campaign 5 [F]. The X value stands for everything that
# drives roll, since X and Y torques cannot be told apart in the data.
_P5 = solar_pressure(SUN_RANGE_AU[5])
SUN_ARM = np.array([-5.597e-08 / _P5, 0.0, -5.657e-05 / _P5])
