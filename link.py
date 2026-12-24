"""The only two packets that cross between the simulation and the flight program."""

import struct
from dataclasses import astuple, dataclass

import numpy as np

SENSOR_PORT, COMMAND_PORT = 9180, 9181


@dataclass
class Sensors:
    frame: int  # guide frame count since the start, -1 means shut down
    x: np.ndarray  # star centroids, guide pixels from the expected place
    y: np.ndarray
    brightness: np.ndarray  # measured over catalogue, 1 is normal
    tracker_ok: float
    tracker: np.ndarray  # star tracker attitude error, arcsec
    wheel_speed: np.ndarray  # rad/s

    FORMAT = struct.Struct("<q18d")

    def pack(self):
        return self.FORMAT.pack(
            self.frame,
            *self.x,
            *self.y,
            *self.brightness,
            self.tracker_ok,
            *self.tracker,
            *self.wheel_speed,
        )

    @classmethod
    def unpack(cls, raw):
        frame, *rest = cls.FORMAT.unpack(raw)
        v = np.array(rest)
        return cls(frame, v[:4], v[4:8], v[8:12], v[12], v[13:16], v[16:18])


@dataclass
class Command:
    frame: int  # the sensor frame this answers
    wheel1: float = 0.0  # N m
    wheel3: float = 0.0
    roll_pos: float = 0.0  # ms
    roll_neg: float = 0.0
    spin_pos: float = 0.0
    spin_neg: float = 0.0
    # the rest is telemetry
    mode: float = 0.0
    science: float = 0.0
    roll: float = 0.0  # arcsec
    roll_sigma: float = 0.0
    roll_torque: float = 0.0  # N m
    stars_used: float = 0.0
    star_age: float = 0.0  # s since a star was last accepted

    FORMAT = struct.Struct("<q13d")

    def pack(self):
        return self.FORMAT.pack(*astuple(self))

    @classmethod
    def unpack(cls, raw):
        return cls(*cls.FORMAT.unpack(raw))
