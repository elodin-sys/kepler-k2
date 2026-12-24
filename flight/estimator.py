"""Kalman filter for attitude error, body rate and the torque from sunlight.

There is no gyro: Kepler had them, but no noise figures were found. The rate
comes from the stars and the equations of motion.

State: error (arcsec), rate (arcsec/s), outside torque (1e-6 N m), xyz each.
"""

import numpy as np

import optics
import params as p

MICRO = 1e-6
AXES = p.wheel_axes()
DT = p.GUIDE_PERIOD
REFRESH = 600  # frames between updates of the motion model, about a minute

# How fast each part of the state may wander, per square root second [A]
TORQUE_WALK = np.array([6e-5, 6e-5, 1e-3])
GATE = 25.0  # squared sigmas for one star's x and y together
BRIGHTNESS = (0.5, 2.0)
MAX_OFFSET = 60.0  # arcsec between tracker and stars


def cross_matrix(v):
    return np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])


class Estimator:
    def __init__(self):
        self.x = np.zeros(9)
        self.P = np.zeros((9, 9))
        self.widen()
        self.P[6:, 6:] = np.diag([0.3, 0.3, 100.0]) ** 2
        self.noise = np.repeat(p.GUIDE_NOISE[None], 2, axis=0).ravel() ** 2
        self.count = 0
        self.Q = np.diag(np.r_[np.zeros(6), TORQUE_WALK**2]) * DT
        shake = p.MOTOR_NOISE * DT * p.ARCSEC * AXES / p.INERTIA[:, None]
        self.Q[3:6, 3:6] = shake @ shake.T

    def widen(self):
        """Forget attitude and rate, keep what was learned about sunlight."""
        self.P[:6] = 0
        self.P[:, :6] = 0
        self.P[:6, :6] = np.diag([2000.0] * 3 + [20.0] * 3) ** 2

    def model(self, wheel_speed):
        stored = AXES @ (p.ROTOR_INERTIA * wheel_speed)
        push = np.diag(p.ARCSEC * MICRO / p.INERTIA)
        f = np.zeros((9, 9))
        f[:3, 3:6] = np.eye(3)
        f[3:6, 3:6] = cross_matrix(stored) / p.INERTIA[:, None]
        f[3:6, 6:] = push
        a = f * DT
        self.step = np.eye(9) + a @ (np.eye(9) + a @ (np.eye(9) + a / 3) / 2)

    def predict(self, torque, wheel_speed, jet_doubt):
        """torque is the known mean torque over the last frame, N m."""
        if self.count % REFRESH == 0:
            self.model(wheel_speed)
        self.count += 1
        self.x = self.step @ self.x
        self.x[:6] += self.step[:6, 6:] @ (torque / MICRO)
        self.P = self.step @ self.P @ self.step.T + self.Q
        if jet_doubt.any():
            self.P[3:6, 3:6] += np.diag((jet_doubt * p.ARCSEC / p.INERTIA) ** 2)

    def correct(self, h, residual, variance):
        ph = self.P @ h.T
        gain = np.linalg.solve(h @ ph + np.diag(variance), ph.T).T
        self.x += gain @ residual
        self.P -= gain @ ph.T
        self.P = 0.5 * (self.P + self.P.T)

    def use_stars(self, s):
        """Returns how many stars passed the brightness and position checks."""
        h = optics.SENSITIVITY
        residual = np.concatenate([s.x, s.y]) - h @ self.x[:3]
        spread = ((h @ self.P[:3, :3]) * h).sum(axis=1) + self.noise
        r2 = residual**2 / spread
        good = (
            (s.brightness > BRIGHTNESS[0])
            & (s.brightness < BRIGHTNESS[1])
            & (r2[:4] + r2[4:] < GATE)
        )
        n = int(good.sum())
        if n:
            pick = np.concatenate([good, good])
            full = np.zeros((2 * n, 9))
            full[:, :3] = h[pick]
            self.correct(full, residual[pick], self.noise[pick])
        return n

    def use_tracker(self, s):
        """The alignment error is fixed, so averaging does not remove it. Leave
        the sunlight torque alone or it would soak that error up."""
        h, noise = np.eye(3, 9), 15.0**2 * np.eye(3)
        gain = np.linalg.solve(self.P[:3, :3] + noise, self.P[:3]).T
        gain[6:] = 0
        self.x += gain @ (s.tracker - self.x[:3])
        keep = np.eye(9) - gain @ h
        self.P = keep @ self.P @ keep.T + gain @ noise @ gain.T

    def star_fix(self, s):
        """Attitude from the stars alone, or None if they do not agree.

        If all of them disagree, try again without each star in turn.
        """
        lit = np.flatnonzero((s.brightness > BRIGHTNESS[0]) & (s.brightness < BRIGHTNESS[1]))
        choices = [lit] + [np.delete(lit, i) for i in range(len(lit))]
        for stars in choices:
            if len(stars) < 3:
                continue
            rows = np.concatenate([stars, stars + 4])
            weight = 1 / np.sqrt(self.noise[rows])
            h = optics.SENSITIVITY[rows] * weight[:, None]
            z = np.concatenate([s.x, s.y])[rows] * weight
            fix = np.linalg.lstsq(h, z, rcond=None)[0]
            if np.sum((z - h @ fix) ** 2) < GATE and np.abs(fix - self.x[:3]).max() < MAX_OFFSET:
                return fix
        return None

    def restart(self, fix):
        """Take a star fix over the tracker. The rate is still known."""
        self.x[:3] = fix
        rate, torque = self.P[3:6, 3:6].copy(), self.P[6:, 6:].copy()
        self.P[:] = 0
        self.P[:3, :3] = np.eye(3)
        self.P[3:6, 3:6] = rate + 0.1**2 * np.eye(3)
        self.P[6:, 6:] = torque

    @property
    def error(self):
        return self.x[:3]

    @property
    def rate(self):
        return self.x[3:6]

    @property
    def torque(self):
        return self.x[6:] * MICRO

    @property
    def sigma(self):
        return np.sqrt(self.P.diagonal()[:3])
