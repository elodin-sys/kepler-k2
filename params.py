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
# Random torque of each motor per guide frame, N m. Set so that Z wobbles by the
# 0.07 arcsec reported in campaign 5 [F]. Roll and Y then come out steadier than
# flight, 0.1 against 0.3 and 0.04 against 0.06 arcsec.
MOTOR_NOISE = 5e-4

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

# Guide clock from the raw science headers [S]. One science frame is 58 guide
# periods of light and 5 of readout, 270 frames make a long cadence, and
# thrusters may fire after every twelfth one.
GUIDE_PERIOD = 0.1037897052288
EXPOSE, READOUT, FRAMES = 58, 5, 270
CADENCE_TICKS = (EXPOSE + READOUT) * FRAMES
WINDOW_TICKS = 12 * CADENCE_TICKS

# Guide stars on modules 1, 5, 21 and 25: direction in body axes from the
# catalogue positions and the campaign 5 attitude [S].
GUIDE_STARS = np.array(
    [
        [0.993129, -0.099011, 0.062389],
        [0.993301, -0.059704, -0.098938],
        [0.993086, 0.059977, 0.100906],
        [0.993281, 0.099278, -0.059469],
    ]
)
GUIDE_STARS /= np.linalg.norm(GUIDE_STARS, axis=1, keepdims=True)
GUIDE_KP = np.array([8.77, 8.64, 11.10, 9.81])
GUIDE_PIXEL = 1.92  # arcsec, Kepler Instrument Handbook [S]
GUIDE_APERTURE = 35  # pixels across [S]
# Frame to frame scatter over sqrt(2) in the campaign 5 burst, column and row
# averaged, in guide pixels [F]. This leaves out the slow drift in the burst.
GUIDE_NOISE = np.array([0.0120, 0.0283, 0.0905, 0.0473])

# Star trackers. No accuracy was found, so both numbers are [A]. The offset
# stands for the tracker to telescope alignment error described in Larson 2014.
TRACKER_NOISE = 3.0  # arcsec per axis
TRACKER_OFFSET = np.array([8.0, -10.0, 6.0])  # arcsec
TRACKER_EVERY = 5  # guide periods, about 2 Hz as the primer suggests

# Thrusters, 1 N each, fired in pairs. On time 20 to 100 ms [S, K2 Handbook
# 2.1.2]. Valve delay and off time are the primer's test values [A].
JET_MIN_MS, JET_MAX_MS, VALVE_DELAY_MS = 20.0, 100.0, 3.0
JET_REST_TICKS = 3
# Roll torque of a pair. The primer's 1.9 N m moves this model 280 to 430
# arcsec in 20 ms, but flight corrections are 20 to 35. 0.05 N m puts those
# corrections between 35 and 95 ms [F].
ROLL_JET = 0.05
# Momentum pair, with the primer's leak into roll [A]
SPIN_JET = np.array([0.1, 0.0, 1.9])
JETS = np.array([[ROLL_JET, 0, 0], [-ROLL_JET, 0, 0], SPIN_JET, -SPIN_JET])
JET_GRAMS_PER_MS = 1000 * 2 * 1.0 / (215 * 9.80665) / 1000  # Isp 215 s, primer [A]

# Z momentum before and after the campaign 5 wheel resets [F]
BIAS_LOW, BIAS_FULL = 15.6, 25.1
