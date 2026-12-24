"""Kepler on two wheels, flown by the separate program in flight/.

    ELODIN_DB_PATH=dbs/two_days elodin run main.py
    elodin editor dbs/two_days

Settings come from the environment: K2_CASE (see CASES), K2_HOURS, K2_POLICY
(predictive or fixed), K2_SEED, K2_TICKS (physics ticks per guide frame) and
K2_DRAW (0 is the standard spacecraft, other numbers are random variations).
"""

import os
import socket
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import elodin as el
import jax.numpy as jnp
import numpy as np

import params as p
import plant
from detectors import Detectors, StarFault
from link import COMMAND_PORT, SENSOR_PORT, Command, Sensors
from schematic import flight_layout


@dataclass
class Case:
    hours: float
    start_error: tuple = (400.0, -300.0, 250.0)  # arcsec
    start_rate: tuple = (0.5, -1.0, 1.0)  # arcsec/s
    faults: tuple = ()
    kick_hour: float = -1.0
    kick: tuple = (0.01, 0.2, 0.5)  # N m s, all in one second


# Every fault size and time here is invented for the test [A].
CASES = {
    "nominal": Case(48.0),
    "faults": Case(
        4.0,
        faults=(
            StarFault(star=1, start=0.5, stop=0.8, brightness=0.0),
            StarFault(star=0, start=1.0, stop=1.3, shift=3.0),
            StarFault(star=3, start=1.5, stop=1.8, brightness=0.3),
            *(StarFault(star=i, start=2.0, stop=2.1, brightness=0.0) for i in range(4)),
        ),
        kick_hour=3.0,
    ),
}

CASE = CASES[os.environ.get("K2_CASE", "nominal")]
HOURS = float(os.environ.get("K2_HOURS", str(CASE.hours)))
POLICY = os.environ.get("K2_POLICY", "predictive")
SEED = int(os.environ.get("K2_SEED", "1"))
TICKS = int(os.environ.get("K2_TICKS", "104"))  # 104 gives 1.002 kHz
PORT_SHIFT = int(os.environ.get("K2_PORT_SHIFT", "0"))
DT = p.GUIDE_PERIOD / TICKS

# What the flight program does not know, all [A]. Roll torque swings by the
# spread seen between quiet stretches of campaign 5; jets are not all equal.
ROLL_SWING, SWING_HOURS = 0.3, 48.0
JET_STRENGTH = np.array([0.95, 1.05, 0.97, 1.0])
START_WHEELS = np.array([3463.0, -3667.0])  # rpm, campaign 5 on 18 May 2015 [S]


@dataclass
class Vehicle:
    """The spacecraft as it really is. The flight program always assumes the
    standard numbers in params.py."""

    roll_torque: float = 1.0
    z_torque: float = 1.0
    phase: float = 0.0  # of the slow swing in roll torque, rad
    inertia: tuple = (1.0, 1.0)  # roll, then Y and Z together
    tilt: float = 1.0
    jets: tuple = tuple(JET_STRENGTH)
    star_noise: float = 1.0
    motor_noise: float = 1.0
    tracker_offset: float = 1.0


def draw_vehicle(number):
    """Ranges are guesses meant to be wide, not measured spreads [A]."""
    if number == 0:
        return Vehicle()
    u = np.random.default_rng([number, 7]).uniform
    return Vehicle(
        roll_torque=u(-1.5, 1.5),
        z_torque=u(0.7, 1.3),
        phase=u(0, 2 * np.pi),
        inertia=(u(0.85, 1.15), u(0.85, 1.15)),
        tilt=u(0.8, 1.2),
        jets=(u(0.7, 1.05), u(0.7, 1.05), u(0.9, 1.05), 1.0),
        star_noise=u(1.0, 2.0),
        motor_noise=u(0.5, 1.5),
        tracker_offset=u(-2.0, 2.0),
    )


VEHICLE = draw_vehicle(int(os.environ.get("K2_DRAW", "0")))

FlightState = plant.component(
    "fsw", (7,), "mode,science,roll,roll_sigma,roll_torque,stars_used,star_age"
)
GuideStars = plant.component("guide_offset", (8,), "x1,x5,x21,x25,y1,y5,y21,y25")  # pixels
Brightness = plant.component("guide_brightness", (4,), "m1,m5,m21,m25")
WheelRpm = plant.component("wheel_rpm", (2,), "rw1,rw3")


@el.dataclass
class Recorded(el.Archetype):
    fsw: FlightState
    guide_offset: GuideStars
    guide_brightness: Brightness
    wheel_rpm: WheelRpm
    jet_cmd: plant.JetCmd
    fuel_used: plant.FuelUsed


def outside_torque():
    size = np.array([VEHICLE.roll_torque, 1.0, VEHICLE.z_torque])
    steady = jnp.array(p.solar_pressure(p.SUN_RANGE_AU[5]) * p.SUN_ARM * size)
    kick, kick_start = jnp.array(CASE.kick), CASE.kick_hour * 3600

    @el.system
    def sunlight(
        tick: el.Query[el.SimulationTick], q: el.Query[plant.SunTorque]
    ) -> el.Query[plant.SunTorque]:
        t = tick[0] * DT
        swing = 1 + ROLL_SWING * jnp.sin(2 * jnp.pi * t / (SWING_HOURS * 3600) + VEHICLE.phase)
        now = steady.at[0].multiply(swing)
        hit = (t >= kick_start) & (t < kick_start + 1.0) & (kick_start >= 0)
        return q.map(plant.SunTorque, lambda _: now + hit * kick)

    return sunlight


@el.map
def rpm(speed: plant.WheelSpeed) -> WheelRpm:
    return speed / p.RPM


class Bridge:
    """Swaps one packet pair with the flight program per guide frame."""

    READS = ("kepler.world_pos", "kepler.wheel_speed")

    def __init__(self, last_frame):
        self.detectors = Detectors(SEED, CASE.faults, VEHICLE.star_noise, VEHICLE.tracker_offset)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", COMMAND_PORT + PORT_SHIFT))
        self.flight = ("127.0.0.1", SENSOR_PORT + PORT_SHIFT)
        self.last_frame = last_frame
        self.missed = 0
        self.fsw = np.zeros(7)
        self.rng = np.random.default_rng([SEED, 1])

    def ask(self, sensors):
        """The first packets may be sent before the flight program is listening."""
        self.sock.settimeout(1.0)
        for _ in range(20 if sensors.frame == 0 else 1):
            try:
                self.sock.sendto(sensors.pack(), self.flight)
                while True:
                    command = Command.unpack(self.sock.recv(1024))
                    if command.frame == sensors.frame:
                        return command
            except (TimeoutError, ConnectionRefusedError):
                continue
        if sensors.frame == 0:
            raise RuntimeError("the flight program did not answer")
        return None

    def post_step(self, tick, ctx):
        frame = tick // TICKS
        now = ctx.component_batch_operation(reads=list(self.READS))
        s = self.detectors.read(frame, now["kepler.world_pos"][:4], now["kepler.wheel_speed"])
        c = self.ask(s)
        writes = {
            "kepler.guide_offset": np.r_[s.x, s.y],
            "kepler.guide_brightness": s.brightness,
        }
        if c is None:
            # wheels keep the last torque, jets must not, and nobody vouches
            # for the exposure
            writes["kepler.fsw"] = self.fsw * [1, 0, 1, 1, 1, 1, 1]
            self.missed += 1
            writes["kepler.jet_cmd"] = np.zeros(4)
        else:
            rough = VEHICLE.motor_noise * p.MOTOR_NOISE * self.rng.standard_normal(2)
            writes["kepler.wheel_cmd"] = np.array([c.wheel1, c.wheel3]) + rough
            writes["kepler.jet_cmd"] = np.array([c.roll_pos, c.roll_neg, c.spin_pos, c.spin_neg])
            writes["kepler.fsw"] = self.fsw = np.array(
                [
                    c.mode,
                    c.science,
                    c.roll,
                    c.roll_sigma,
                    c.roll_torque,
                    c.stars_used,
                    c.star_age,
                ]
            )
        ctx.component_batch_operation(writes=writes)
        if frame >= self.last_frame:
            self.sock.sendto(
                Sensors(-1, *np.zeros((3, 4)), 0, np.zeros(3), np.zeros(2)).pack(), self.flight
            )
            print(f"packets missed: {self.missed} of {frame + 1}")


def main():
    total = round(HOURS * 3600 / p.GUIDE_PERIOD)
    world = el.World()
    plant.spawn(
        world,
        START_WHEELS * p.RPM,
        np.zeros(3),
        error=CASE.start_error,
        rate=np.array(CASE.start_rate) / p.ARCSEC,
        inertia=p.INERTIA * np.array(VEHICLE.inertia)[[0, 1, 1]],
        extra=[
            Recorded(
                jnp.zeros(7),
                jnp.zeros(8),
                jnp.ones(4),
                jnp.array(START_WHEELS),
                jnp.zeros(4),
                jnp.zeros(()),
            )
        ],
    )
    world.schematic(flight_layout(), "kepler.kdl")
    if len(sys.argv) > 1 and sys.argv[1] in ("run", "editor"):
        world.recipe(
            el.s10.PyRecipe.process(
                name="flight",
                cmd=sys.executable,
                args=[
                    "-m",
                    "flight",
                    *("--policy", POLICY),
                    *("--sensor-port", str(SENSOR_PORT + PORT_SHIFT)),
                    *("--command-port", str(COMMAND_PORT + PORT_SHIFT)),
                ],
                cwd=str(Path(__file__).parent),
            )
        )
    system = (
        outside_torque()
        | plant.valves(DT, TICKS, VEHICLE.jets)
        | plant.dynamics(DT, jnp.array(p.wheel_axes(p.TILT * VEHICLE.tilt)))
        | plant.measure
        | rpm
    )
    bridge = Bridge(total - 1)
    world.run(
        system,
        simulation_rate=1 / DT,
        telemetry_rate=1 / p.GUIDE_PERIOD,
        max_ticks=total * TICKS,
        start_timestamp=int(datetime(2015, 5, 18, tzinfo=UTC).timestamp() * 1e6),
        db_path=os.environ.get("ELODIN_DB_PATH"),
        interactive=False,
        post_step=bridge.post_step,
    )


if __name__ == "__main__":
    main()
