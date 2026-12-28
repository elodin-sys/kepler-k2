"""Campaign 5, 18 to 22 May 2015: the model next to the flight record.

Wheel speed drift comes from the sunlight model. Roll drift uses the mean roll torque
measured on the first two days. The thruster corrections are not:
their size and time are read from the flight data and applied as inputs, since
the archive has no firing log. This run uses a plain pointing loop with perfect
attitude, not flight software.

    ELODIN_DB_PATH=dbs/replay elodin run replay.py
    elodin editor dbs/replay
"""

import os
from datetime import UTC, datetime

import elodin as el
import jax.numpy as jnp
import numpy as np

import params as p
import plant
import sunlight
from campaigns import CAMPAIGNS
from evidence.fit_roll import TRAIN_HOURS, series
from evidence.records import wheel_speeds
from schematic import replay_layout

DT = float(os.environ.get("K2_DT", "0.1"))
TELEMETRY_S = 4.0
HOURS = float(os.environ.get("K2_HOURS", "96"))

# Hours after the window start: end of one quiet stretch, start of the next.
CORRECTIONS = [
    (8.68, 8.95),
    (20.50, 20.75),
    (32.25, 32.50),
    (44.02, 44.30),
    (55.82, 56.10),
    (79.35, 79.60),
]
WHEEL_RESETS = [(14.60, 15.60), (61.70, 62.70)]

FlightRoll = plant.component("roll", ())  # arcsec
FlightWheels = plant.component("wheel_rpm", (2,), "rw1,rw3")
ModelRoll = plant.component("roll", ())
ModelWheels = plant.component("wheel_rpm", (2,), "rw1,rw3")


@el.dataclass
class Readout(el.Archetype):
    roll: FlightRoll
    wheel_rpm: FlightWheels


YZ = np.linalg.inv(p.wheel_axes()[1:])
W0 = 2 * np.pi * p.BANDWIDTH_HZ


@el.map
def hold_pointing(err: plant.PointingError, rate: plant.BodyRate) -> plant.WheelCmd:
    """Point Y and Z with the two wheels. Roll is left alone."""
    want = -p.JYZ * (W0**2 * err[1:] / p.ARCSEC + 2 * p.DAMPING * W0 * rate[1:])
    return -jnp.array(YZ) @ want


def settled(t, roll, hour, side):
    span = (hour - 0.1, hour) if side == "before" else (hour, hour + 0.1)
    m = (t >= span[0] * 3600) & (t < span[1] * 3600)
    return np.median(roll[m])


def thruster_inputs(t, roll, tw, hz, speeds):
    """Torque pulses (start, length, xyz) that match the recorded changes."""
    pulses = []
    for before, after in CORRECTIONS + WHEEL_RESETS:
        step = settled(t, roll, after, "after") - settled(t, roll, before, "before")
        load = np.interp(after * 3600, tw, hz)
        if (before, after) in WHEEL_RESETS:
            gain = [
                np.interp(after * 3600, tw, s) - np.interp((before - 0.1) * 3600, tw, s)
                for s in speeds
            ]
            push = p.wheel_axes() @ (p.ROTOR_INERTIA * p.RPM * np.array(gain))
            pulses.append((before * 3600, 600.0, list(push / 600.0)))
            pulses.append((after * 3600 - 300, 2.0, [p.TILT * load * step / p.ARCSEC / 2, 0, 0]))
        else:
            pulses.append((before * 3600, 2.0, [p.TILT * load * step / p.ARCSEC / 2, 0, 0]))
    return pulses


def fire(pulses):
    start = jnp.array([a for a, _, _ in pulses])
    stop = jnp.array([a + n for a, n, _ in pulses])
    torque = jnp.array([v for _, _, v in pulses], dtype=float)

    @el.system
    def jets(
        tick: el.Query[el.SimulationTick], q: el.Query[plant.JetTorque]
    ) -> el.Query[plant.JetTorque]:
        now = (tick[0] - 1) * DT  # ticks count from 1
        on = (now >= start) & (now < stop)
        return q.map(plant.JetTorque, lambda _: on.astype(float) @ torque)

    return jets


def play_flight(t, roll, tw, speeds):
    grid = np.arange(0, HOURS * 3600 + TELEMETRY_S, TELEMETRY_S)
    roll = jnp.array(np.interp(grid, t, roll))
    speeds = jnp.array(np.stack([np.interp(grid, tw, s) for s in speeds], axis=1))

    @el.system
    def flight(
        tick: el.Query[el.SimulationTick], q: el.Query[FlightRoll, plant.FlightMark]
    ) -> el.Query[FlightRoll, FlightWheels]:
        i = jnp.int64(tick[0] * DT / TELEMETRY_S)
        return q.map((FlightRoll, FlightWheels), lambda *_: (roll[i], speeds[i]))

    return flight


@el.map
def readout(err: plant.PointingError, speed: plant.WheelSpeed) -> tuple[ModelRoll, ModelWheels]:
    return err[0], speed / p.RPM


def main():
    t, roll, tw, hz = series(5)
    w = wheel_speeds(5)
    start_speed = np.array([w["rw1"][:5].mean(), w["rw3"][:5].mean()])
    start_roll = settled(t, roll, 0.0, "after")

    world = el.World()
    # Z from the sunlight model at the middle of the window. Roll is the mean of the
    # measured values of the first two days, so the other two are not used.
    sky = CAMPAIGNS[5]
    direction, far = sunlight.sun_path(5, sky.mjd, 48.0)
    hours, roll_torque = (np.array(v) for v in sky.roll_torque)
    sun = np.array(
        [
            1e-9 * roll_torque[hours < TRAIN_HOURS].mean(),
            0.0,
            sunlight.torque(direction, far, sunlight.FITTED)[2],
        ]
    )
    plant.spawn(
        world,
        start_speed * p.RPM,
        sun,
        error=(start_roll, 0.0, 0.0),
        extra=[Readout(jnp.float64(start_roll), jnp.array(start_speed))],
    )
    world.spawn(
        [Readout(jnp.float64(start_roll), jnp.array(start_speed)), plant.Flight(jnp.zeros(()))],
        name="flight",
    )
    world.schematic(replay_layout(), "replay.kdl")
    system = (
        fire(thruster_inputs(t, roll, tw, hz, (w["rw1"], w["rw3"])))
        | hold_pointing
        | plant.dynamics(DT)
        | plant.measure
        | readout
        | play_flight(t, roll, tw, (w["rw1"], w["rw3"]))
    )
    begin = datetime(2015, 5, 18, tzinfo=UTC)
    world.run(
        system,
        simulation_rate=1 / DT,
        telemetry_rate=1 / TELEMETRY_S,
        max_ticks=round(HOURS * 3600 / DT),
        start_timestamp=int(begin.timestamp() * 1e6),
        db_path=os.environ.get("ELODIN_DB_PATH"),
        interactive=False,
    )


if __name__ == "__main__":
    main()
