"""Where Kepler's eight 1 N thrusters sit and which way they push.

Places and directions are measured from the "Kepler (A)" model in NASA's 3D
Resources. All eight push forward along the telescope and inwards. Seen from the end
they point almost at the telescope axis, so each gives very little roll torque.
"""

from itertools import combinations

import numpy as np

HEIGHT = 0.16  # m above the bottom of the bus in sunlight.py

# Y and Z place in metres, then the direction of the push
JETS = np.array(
    [
        [1.165, -0.632, 0.866, -0.434, 0.251],
        [1.165, 0.629, 0.865, -0.434, -0.250],
        [1.129, -0.694, 0.866, -0.434, 0.250],
        [1.129, 0.691, 0.866, -0.432, -0.250],
        [-1.123, 0.694, 0.866, 0.430, -0.255],
        [-1.130, -0.689, 0.867, 0.436, 0.243],
        [-1.159, 0.633, 0.866, 0.431, -0.254],
        [-1.165, -0.626, 0.866, 0.438, 0.243],
    ]
)
THRUST = 1.0  # N, launch press kit


def torques(centre, jets=JETS):
    """Torque of each jet in N m about a centre of mass this far along the telescope."""
    place = np.column_stack([np.full(len(jets), HEIGHT - centre), jets[:, 0], jets[:, 1]])
    return THRUST * np.cross(place, jets[:, 2:])


def pairs(centre, tilt):
    """Every pair of jets: numbers, torque, and the part of it that moves roll."""
    t = torques(centre)
    out = [(i, j, t[i] + t[j]) for i, j in combinations(range(len(t)), 2)]
    return [(i, j, v, v[0] - tilt * v[1]) for i, j, v in out]
