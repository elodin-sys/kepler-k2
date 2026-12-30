"""Kepler on two wheels, flown by the separate program in flight/.

    ELODIN_DB_PATH=dbs/two_days elodin run main.py
    elodin editor dbs/two_days

Settings come from the environment: K2_CASE (see CASES), K2_HOURS, K2_POLICY
(predictive or fixed), K2_SEED, K2_TICKS (physics ticks per guide frame) and
K2_DRAW (0 is the standard spacecraft, other numbers are random variations).
K2_CAMPAIGN picks the sky and the sunlight.
"""

import os
import socket
import sys
from dataclasses import dataclass
from pathlib import Path

import elodin as el
import jax.numpy as jnp
import numpy as np

import focal_plane
import params as p
import plant
import sunlight
from campaigns import CAMPAIGNS
from detectors import Detectors, StarFault
from link import COMMAND_PORT, SENSOR_PORT, Command, Sensors
from optics import CAMPAIGN
from schematic import OVERLAYS, STARTS, TRAIL, ZOOM_STAR, flight_layout
from starlight import ScienceStar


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

SKY = CAMPAIGNS[int(CAMPAIGN)]
CASE = CASES[os.environ.get("K2_CASE", "nominal")]
HOURS = float(os.environ.get("K2_HOURS", str(CASE.hours)))
POLICY = os.environ.get("K2_POLICY", "predictive")
SEED = int(os.environ.get("K2_SEED", "1"))
TICKS = int(os.environ.get("K2_TICKS", "104"))  # 104 gives 1.002 kHz
PORT_SHIFT = int(os.environ.get("K2_PORT_SHIFT", "0"))
DT = p.GUIDE_PERIOD / TICKS

# The flight program does not know that the jets are not all equal [A]
JET_STRENGTH = np.array([0.95, 1.05, 0.97, 1.0])


@dataclass
class Vehicle:
    """The spacecraft as it really is. The flight program always assumes the
    standard numbers in params.py."""

    roll_torque: float = 1.0
    z_torque: float = 1.0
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
        inertia=(u(0.85, 1.15), u(0.85, 1.15)),
        tilt=u(0.8, 1.2),
        jets=(u(0.7, 1.05), u(0.7, 1.05), u(0.9, 1.05), 1.0),
        star_noise=u(1.0, 2.0),
        motor_noise=u(0.5, 1.5),
        tracker_offset=u(-2.0, 2.0),
    )


VEHICLE = draw_vehicle(int(os.environ.get("K2_DRAW", "0")))

TRAIL_NAMES = [f"{axis}{i}" for i in range(TRAIL) for axis in "uv"]

FlightState = plant.component(
    "fsw", (7,), "mode,science,roll,roll_sigma,roll_torque,stars_used,star_age"
)
GuideStars = plant.component("guide_offset", (8,), "x1,x5,x21,x25,y1,y5,y21,y25")  # pixels
Brightness = plant.component("guide_brightness", (4,), "m1,m5,m21,m25")
WheelRpm = plant.component("wheel_rpm", (2,), "rw1,rw3")
LightChange = plant.component("light_change", (2,), "centre,edge")  # percent
Roll = plant.component("roll", ())  # arcsec
# Direction to the Sun as the spacecraft sees it
SunDirection = plant.component("sun_direction", (3,), "x,y,z")
# Sunlight torque about Z in 1e-6 N m, and the part that makes roll creep in 1e-9 N m
SunPush = plant.component("sun_push", (2,), "z,roll")
TurnRate = plant.component("turn_rate", (3,), "x,y,z")  # arcsec/s
# A pulse is one sample long and gets lost when the graph shows hours, so keep the last one
LatestPulse = plant.component("latest_pulse", (4,), "roll_pos,roll_neg,spin_pos,spin_neg")  # ms
# Where the middle of the field and one guide star are in the zoomed pictures, image pixels
MiddlePixel = plant.component("middle_pixel", (2,), "u,v")
GuidePixel = plant.component("guide_pixel", (2,), "u,v")
# The guide star now and at the last full hours, newest first
GuideTrail = plant.component("guide_trail", (2 * TRAIL,), ",".join(TRAIL_NAMES))
# How far the middle of the field, the guide star and the worst place 8 degrees out are from
# where they should be. The first is also given in arcsec.
Offset = plant.component("offset", (4,), "arcsec,pixels,guide_pixels,edge_pixels")
SinceFiring = plant.component("since_firing", ())  # hours
# not world_pos, or the integrator would try to move it
Pose = plant.component("pose", (7,), "q0,q1,q2,q3,x,y,z")


@el.dataclass
class Recorded(el.Archetype):
    fsw: FlightState
    guide_offset: GuideStars
    guide_brightness: Brightness
    wheel_rpm: WheelRpm
    jet_cmd: plant.JetCmd
    fuel_used: plant.FuelUsed
    light_change: LightChange
    sun_direction: SunDirection
    sun_push: SunPush
    turn_rate: TurnRate
    latest_pulse: LatestPulse
    middle_pixel: MiddlePixel
    guide_pixel: GuidePixel
    guide_trail: GuideTrail
    offset: Offset
    since_firing: SinceFiring


@el.dataclass
class Record(el.Archetype):
    flight_mark: plant.FlightMark
    roll: Roll
    wheel_rpm: WheelRpm


@el.dataclass
class Shown(el.Archetype):
    """Copy of the spacecraft with its pointing error magnified, for the 3D view."""

    pose: Pose


MAGNIFY = 1000
LARGEST = np.radians(45)  # or it would tumble in the first minutes


def magnified(error):
    turn = np.asarray(error) * MAGNIFY / p.ARCSEC
    angle = np.linalg.norm(turn)
    turn *= min(1.0, LARGEST / max(angle, 1e-12))
    angle = min(angle, LARGEST)
    axis = turn / max(angle, 1e-12)
    return np.concatenate([axis * np.sin(angle / 2), [np.cos(angle / 2)], np.zeros(3)])


def flight_record():
    """What the real spacecraft did in the same days, if the data is here. Left out
    when the torque is predicted, so that run cannot see the answer."""
    if SKY.roll_torque is None:
        return None
    try:
        from evidence.fit_roll import series
        from evidence.records import wheel_speeds

        seconds, roll, wheel_seconds, _ = series(int(CAMPAIGN))
        speeds = wheel_speeds(int(CAMPAIGN))
    except FileNotFoundError:
        return None
    return seconds, roll, wheel_seconds, speeds["rw1"], speeds["rw3"]


def outside_torque():
    """Z torque comes from the Sun's direction and the shape in sunlight.py. That model
    gets roll wrong when the pointing is perfect. Where flight has been measured, that
    roll torque is used and the model only adds how X and Y change as the spacecraft
    turns. Otherwise the model gives everything."""
    replayed = SKY.roll_torque is not None
    hours, roll = (jnp.array(v) for v in SKY.roll_torque or ((0.0, 1.0), (0.0, 0.0)))
    roll = roll * 1e-9 * VEHICLE.roll_torque
    grid = np.arange(0.0, HOURS + 2.0)
    path, far = (jnp.array(v) for v in sunlight.sun_path(int(CAMPAIGN), SKY.mjd, grid))
    kick, kick_start = jnp.array(CASE.kick), CASE.kick_hour * 3600

    @el.system
    def light(
        tick: el.Query[el.SimulationTick], q: el.Query[el.WorldPos]
    ) -> el.Query[plant.SunTorque, SunDirection]:
        t = tick[0] * DT
        sun = jnp.stack([jnp.interp(t / 3600, grid, path[:, i]) for i in range(3)])
        away = jnp.interp(t / 3600, grid, far)
        straight = sunlight.torque(sun, away, sunlight.FITTED, jnp)
        hit = (t >= kick_start) & (t < kick_start + 1.0) & (kick_start >= 0)
        measured = jnp.array([jnp.interp(t / 3600, hours, roll), 0.0, 0.0])

        def one(pos):
            seen = pos.angular().inverse() @ sun
            model = sunlight.torque(seen, away, sunlight.FITTED, jnp)
            model = model - replayed * straight * jnp.array([1.0, 1.0, 0.0])
            return VEHICLE.z_torque * model + measured + hit * kick, seen

        return q.map((plant.SunTorque, SunDirection), one)

    return light


@el.map
def rpm(speed: plant.WheelSpeed) -> WheelRpm:
    return speed / p.RPM


@el.map
def for_the_graphs(
    sun: plant.SunTorque, rate: plant.BodyRate, asked: plant.JetCmd, last: LatestPulse
) -> tuple[SunPush, TurnRate, LatestPulse]:
    push = jnp.array([1e6 * sun[2], 1e9 * (sun[0] - p.TILT * sun[1])])
    return push, rate * p.ARCSEC, jnp.where(asked > 0, asked, last)


@el.map
def focal(pos: el.WorldPos, error: plant.PointingError) -> tuple[MiddlePixel, GuidePixel, Offset]:
    q = pos.angular().vector()
    middle, edge = focal_plane.MIDDLE, focal_plane.EDGE
    centre = middle.image(focal_plane.BORESIGHT, q, jnp)
    guide = edge.image(focal_plane.GUIDE, q, jnp)
    offset = [
        jnp.hypot(error[1], error[2]),
        middle.distance(centre, jnp),
        edge.distance(guide, jnp),
        focal_plane.edge_shift(error, jnp),
    ]
    return centre, guide, jnp.array(offset)


@el.system
def memory(
    tick: el.Query[el.SimulationTick],
    q: el.Query[GuidePixel, plant.JetCmd, GuideTrail, SinceFiring],
) -> el.Query[GuideTrail, SinceFiring]:
    hour = round(3600 / DT)
    full = tick[0] % hour == 0

    def one(now, asked, trail, since):
        moved = focal_plane.pushed(trail, now, jnp)
        fired = (asked >= p.JET_MIN_MS).any()
        return jnp.where(full, moved, trail), jnp.where(fired, 0.0, since + DT / 3600)

    return q.map((GuideTrail, SinceFiring), one)


class Bridge:
    """Swaps one packet pair with the flight program per guide frame."""

    READS = ("kepler.world_pos", "kepler.wheel_speed", "kepler.pointing_error")

    def __init__(self, last_frame):
        self.detectors = Detectors(
            SEED,
            CASE.faults,
            VEHICLE.star_noise,
            VEHICLE.tracker_offset,
        )
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", COMMAND_PORT + PORT_SHIFT))
        self.flight = ("127.0.0.1", SENSOR_PORT + PORT_SHIFT)
        self.last_frame = last_frame
        self.missed = 0
        self.stars = [ScienceStar(int(CAMPAIGN), name) for name in ("centre", "edge")]
        self.record = flight_record()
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
            "kepler.light_change": np.array(
                [100 * (x.light(now["kepler.pointing_error"]) - 1) for x in self.stars]
            ),
            "show.pose": magnified(now["kepler.pointing_error"]),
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
        if self.record:
            seconds, roll, wheel_seconds, *rpm = self.record
            t = frame * p.GUIDE_PERIOD
            writes["flight.roll"] = np.array(np.interp(t, seconds, roll))
            writes["flight.wheel_rpm"] = np.array([np.interp(t, wheel_seconds, w) for w in rpm])
        ctx.component_batch_operation(writes=writes)
        if frame >= self.last_frame:
            self.sock.sendto(
                Sensors(-1, *np.zeros((3, 4)), 0, np.zeros(3), np.zeros(2)).pack(), self.flight
            )
            print(f"packets missed: {self.missed} of {frame + 1}")


def main():
    total = round(HOURS * 3600 / p.GUIDE_PERIOD)
    world = el.World()
    kepler = plant.spawn(
        world,
        np.array(SKY.wheels) * p.RPM,
        np.zeros(3),
        error=CASE.start_error,
        rate=np.array(CASE.start_rate) / p.ARCSEC,
        inertia=p.INERTIA * np.array(VEHICLE.inertia)[[0, 1, 1]],
        extra=[
            Recorded(
                jnp.zeros(7),
                jnp.zeros(8),
                jnp.ones(4),
                jnp.array(np.array(SKY.wheels)),
                jnp.zeros(4),
                jnp.zeros(()),
                jnp.zeros(2),
                jnp.array([0.0, 1.0, 0.0]),
                jnp.zeros(2),
                jnp.zeros(3),
                jnp.zeros(4),
                jnp.zeros(2),
                jnp.zeros(2),
                jnp.full(2 * TRAIL, jnp.nan),
                jnp.zeros(4),
                jnp.array(jnp.nan),
            )
        ],
    )
    for view in (focal_plane.WHOLE, focal_plane.MIDDLE, focal_plane.EDGE):
        pitch, yaw = view.turn
        world.sensor_camera(
            kepler,
            view.name,
            width=view.side,
            height=view.side,
            fov=view.fov,
            near=STARTS[view.name],
            far=2 * ZOOM_STAR,
            rot_offset=[0.0, pitch, yaw],
            render_local=True,
        )
    world.spawn([Shown(jnp.array(magnified(np.zeros(3))))], name="show")
    bridge = Bridge(total - 1)
    if bridge.record:
        world.spawn(
            [Record(jnp.zeros(()), jnp.zeros(()), jnp.array(SKY.wheels))],
            name="flight",
        )
    world.schematic(flight_layout(bridge.record is not None), "kepler.kdl")
    if not OVERLAYS:
        print("This Elodin draws no markers over camera pictures, see README.md")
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
                env={"K2_CAMPAIGN": CAMPAIGN},
            )
        )
    system = (
        outside_torque()
        | plant.valves(DT, TICKS, VEHICLE.jets)
        | plant.dynamics(DT, jnp.array(p.wheel_axes(p.TILT * VEHICLE.tilt)))
        | plant.measure
        | rpm
        | for_the_graphs
        | focal
        | memory
    )
    world.run(
        system,
        simulation_rate=1 / DT,
        telemetry_rate=1 / p.GUIDE_PERIOD,
        max_ticks=total * TICKS,
        start_timestamp=int(SKY.begin.timestamp() * 1e6),
        db_path=os.environ.get("ELODIN_DB_PATH"),
        interactive=False,
        post_step=bridge.post_step,
    )


if __name__ == "__main__":
    main()
