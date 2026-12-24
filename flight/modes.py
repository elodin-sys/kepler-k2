"""Mode logic of the flight program."""

from enum import IntEnum

import numpy as np

import params as p
from flight import control, roll
from flight.estimator import Estimator
from link import Command


class Mode(IntEnum):
    COARSE = 0  # star trackers, waiting for the guide stars
    FINE = 1  # guide stars, science
    TWEAK = 2  # roll correction
    RESAT = 3  # thrusters refill the wheels
    RECOVER = 4  # guide stars lost


def frames(seconds):
    return round(seconds / p.GUIDE_PERIOD)


# All [A]
DWELL = frames(60)  # steady this long before science
LOST = frames(2)  # no star accepted for this long
MAX_SIGMA = 3.0  # arcsec of roll doubt before lock is given up
FINE_SIGMA = 0.5
SMOOTH = frames(20)  # averaging of the roll still to go, wheel noise shakes it
STEADY_ERROR = 1.0  # arcsec
STEADY_ROLL = 2.0  # arcsec still to go before roll counts as settled
SPIN_EVERY = 10  # frames between momentum pulses
SPIN_MS = 20.0
TRACKER_ROLL = 30.0  # arcsec, not worth fuel below this on the tracker alone
JET_DOUBT = 0.15  # fraction of an impulse the filter treats as unknown


class FlightProgram:
    def __init__(self, policy="predictive"):
        self.policy = roll.POLICIES[policy]
        self.est = Estimator()
        self.mode = Mode.COARSE
        self.motor = np.zeros(2)
        self.jets = np.zeros(4)
        self.on_stars = False
        self.age = 0
        self.steady = 0
        self.to_go = 0.0
        self.rest = 0  # frames until the roll jets may fire again
        self.target = 0.0
        self.unload = 0.0  # Z impulse the wheels still have to take up, N m s

    def step(self, s):
        impulse = self.jets @ p.JETS / 1000
        self.est.predict(
            impulse / p.GUIDE_PERIOD - control.AXES @ self.motor,
            s.wheel_speed,
            JET_DOUBT * np.abs(impulse),
        )
        searching = self.mode in (Mode.COARSE, Mode.RECOVER)
        if searching and not self.on_stars:
            if s.tracker_ok:
                self.est.use_tracker(s)
            fix = self.est.star_fix(s)
            if fix is not None:
                self.est.restart(fix)
                self.on_stars = True
        used = self.est.use_stars(s) if self.on_stars else 0
        self.age = 0 if used else self.age + 1
        self.rest = max(0, self.rest - 1)

        self.jets = np.zeros(4)
        if self.on_stars and (self.age > LOST or self.est.sigma[0] > MAX_SIGMA):
            self.on_stars = False
            self.est.widen()
            self.unload = 0.0
            self.target = 0.0
            if not searching:
                self.enter(Mode.RECOVER)
        getattr(self, self.mode.name.lower())(s, used)

        share = self.unload / (SPIN_EVERY * p.GUIDE_PERIOD)
        self.unload -= share * p.GUIDE_PERIOD
        self.motor = control.wheels(self.est, s.wheel_speed, np.array([0.0, 0.0, share]))
        science = self.mode == Mode.FINE and self.age == 0
        return Command(
            s.frame,
            *self.motor,
            *self.jets,
            mode=float(self.mode),
            science=float(science),
            roll=self.est.error[0],
            roll_sigma=self.est.sigma[0],
            roll_torque=control.roll_torque(self.est),
            stars_used=float(used),
            star_age=self.age * p.GUIDE_PERIOD,
        )

    def enter(self, mode):
        self.mode = mode
        self.steady = 0

    def push_roll(self, change, s):
        """Fire one roll pulse if it would help. True when nothing is left to do."""
        ms = control.roll_pulse(change, s.wheel_speed)
        if ms and not self.rest:
            self.jets[0 if ms > 0 else 1] = abs(ms)
            self.rest = p.JET_REST_TICKS
        return ms == 0

    def coarse(self, s, used):
        # roll swings while Y and Z are still slewing, so wait before spending fuel
        if np.abs(self.est.error[1:]).max() < STEADY_ERROR:
            change = self.target - control.rest_roll(self.est, s.wheel_speed)
            enough = roll.LIMIT / 2 if self.on_stars else TRACKER_ROLL
            if abs(change) > max(enough, 3 * control.rest_sigma(self.est, s.wheel_speed)):
                self.push_roll(change, s)
        locked = used >= 3 and self.est.sigma.max() < FINE_SIGMA
        self.finish(s, locked)

    recover = coarse

    def finish(self, s, ready):
        """Back to science once pointing has been steady for a while."""
        to_go = control.rest_roll(self.est, s.wheel_speed) - self.est.error[0]
        self.to_go += (to_go - self.to_go) / SMOOTH
        steady = (
            ready
            and np.abs(self.est.error[1:]).max() < STEADY_ERROR
            and abs(self.to_go) < STEADY_ROLL
            and abs(self.est.error[0]) < roll.LIMIT + 5
        )
        self.steady = self.steady + 1 if steady else 0
        if self.steady >= DWELL:
            self.enter(Mode.FINE)

    def fine(self, s, used):
        if s.frame == 0 or s.frame % p.WINDOW_TICKS:
            return
        rate = control.drift_rate(self.est, s.wheel_speed)
        if control.bias(s.wheel_speed) < p.BIAS_LOW:
            # drift will be slower with full wheels
            rate *= control.bias(s.wheel_speed) / p.BIAS_FULL
            self.target = np.clip(-rate * roll.PERIOD, -roll.LIMIT, roll.LIMIT)
            self.enter(Mode.RESAT)
            return
        target = self.policy(self.est.error[0], rate)
        if target is not None:
            self.target = target
            self.enter(Mode.TWEAK)

    def tweak(self, s, used):
        left = self.target - control.rest_roll(self.est, s.wheel_speed)
        self.finish(s, self.push_roll(left, s))

    def resat(self, s, used):
        full = control.bias(s.wheel_speed) + self.unload >= p.BIAS_FULL
        if not full and s.frame % SPIN_EVERY == 0:
            self.jets[2] = SPIN_MS
            self.unload += p.SPIN_JET[2] * SPIN_MS / 1000
        # the momentum jets leak into roll, so keep correcting it
        done = self.push_roll(self.target - control.rest_roll(self.est, s.wheel_speed), s)
        self.finish(s, full and done)
