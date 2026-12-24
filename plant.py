"""Kepler as a rigid body with two reaction wheels, sunlight and thrusters.

The world frame is the commanded attitude, so body and world axes match when
the pointing is perfect. X is the telescope axis, Y the Sun side.
"""

from dataclasses import field
from typing import Annotated

import elodin as el
import jax
import jax.numpy as jnp

import params as p

F64 = el.PrimitiveType.F64


def component(name, size, names=None, **meta):
    if names:
        meta["element_names"] = names
    return Annotated[jax.Array, el.Component(name, el.ComponentType(F64, size), metadata=meta)]


WheelSpeed = component("wheel_speed", (2,), "rw1,rw3")  # rad/s
WheelCmd = component("wheel_cmd", (2,), "rw1,rw3")  # motor torque request, N m
WheelTorque = component("wheel_torque", (2,), "rw1,rw3")  # torque applied
JetTorque = component("jet_torque", (3,), "x,y,z")  # body frame, N m
SunTorque = component("sun_torque", (3,), "x,y,z")  # body frame, N m
PointingError = component("pointing_error", (3,), "x,y,z")  # arcsec
BodyRate = component("body_rate", (3,), "x,y,z")  # rad/s

AXES = jnp.array(p.wheel_axes())


@el.dataclass
class Spacecraft(el.Archetype):
    wheel_speed: WheelSpeed
    sun_torque: SunTorque
    wheel_cmd: WheelCmd = field(default_factory=lambda: jnp.zeros(2))
    wheel_torque: WheelTorque = field(default_factory=lambda: jnp.zeros(2))
    jet_torque: JetTorque = field(default_factory=lambda: jnp.zeros(3))
    pointing_error: PointingError = field(default_factory=lambda: jnp.zeros(3))
    body_rate: BodyRate = field(default_factory=lambda: jnp.zeros(3))


@el.map
def measure(pos: el.WorldPos, vel: el.WorldVel) -> tuple[PointingError, BodyRate]:
    q = pos.angular().vector()
    small = 2.0 * jnp.sign(q[3]) * q[:3]
    return small * p.ARCSEC, pos.angular().inverse() @ vel.angular()


def spin_wheels(dt):
    """Once per tick, outside the integrator, so RK4 stages do not repeat it."""

    @el.map
    def step(cmd: WheelCmd, speed: WheelSpeed) -> tuple[WheelTorque, WheelSpeed]:
        torque = jnp.clip(cmd, -p.WHEEL_TORQUE_MAX, p.WHEEL_TORQUE_MAX)
        return torque, speed + torque / p.ROTOR_INERTIA * dt

    return step


def body_torque(dt):
    @el.map
    def effector(
        force: el.Force,
        pos: el.WorldPos,
        vel: el.WorldVel,
        speed: WheelSpeed,
        motor: WheelTorque,
        jets: JetTorque,
        sun: SunTorque,
    ) -> el.Force:
        rate = pos.angular().inverse() @ vel.angular()
        # speed is already stepped, so go back half a tick to the midpoint
        stored = AXES @ (p.ROTOR_INERTIA * speed - 0.5 * dt * motor)
        torque = jets + sun - AXES @ motor - jnp.cross(rate, stored)
        return force + el.SpatialForce(torque=pos.angular() @ torque)

    return effector


def dynamics(dt):
    return spin_wheels(dt) | el.six_dof(sys=body_torque(dt), integrator=el.Integrator.Rk4)


def spawn(world, wheel_speed, sun_torque, roll=0.0, rate=(0.0, 0.0, 0.0), extra=()):
    """roll in arcsec, rate in rad/s, wheel_speed in rad/s."""
    half = 0.5 * roll / p.ARCSEC
    attitude = el.Quaternion(jnp.array([jnp.sin(half), 0.0, 0.0, jnp.cos(half)]))
    return world.spawn(
        [
            el.Body(
                world_pos=el.SpatialTransform(angular=attitude),
                world_vel=el.SpatialMotion(angular=jnp.array(rate)),
                inertia=el.SpatialInertia(p.MASS, jnp.array(p.INERTIA)),
            ),
            Spacecraft(jnp.asarray(wheel_speed), jnp.asarray(sun_torque)),
            *extra,
        ],
        name="kepler",
    )


# Marks the entity that plays back recorded data, so model systems skip it.
FlightMark = component("flight_mark", ())


@el.dataclass
class Flight(el.Archetype):
    flight_mark: FlightMark
