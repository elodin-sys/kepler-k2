import elodin as el
import jax.numpy as jnp
import numpy as np
import pytest

import params as p
import plant

SPIN = np.array([3500.0, -3500.0]) * p.RPM


def simulate(seconds, dt, before=None, **state):
    world = el.World()
    plant.spawn(world, **{"wheel_speed": SPIN, "sun_torque": np.zeros(3), **state})
    system = plant.dynamics(dt) | plant.measure
    if before is not None:
        system = before | system
    sim = world.build(system, simulation_rate=1 / dt)
    sim.run(round(seconds / dt), show_progress=False)
    return sim.history(
        ["kepler.world_pos", "kepler.world_vel", "kepler.wheel_speed", "kepler.pointing_error"]
    )


def column(df, name):
    return np.array(df[f"kepler.{name}"].to_list())


def rotate(q, v):
    u, w = q[:, :3], q[:, 3:]
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def momentum(df):
    """Total angular momentum in inertial axes."""
    q = column(df, "world_pos")[:, :4]
    conj = q * np.array([-1, -1, -1, 1])
    rate = rotate(conj, column(df, "world_vel")[:, :3])
    wheels = column(df, "wheel_speed") * p.ROTOR_INERTIA @ p.wheel_axes().T
    return rotate(q, rate * p.INERTIA + wheels)


def constant_motor(torque):
    @el.map
    def command(_: plant.WheelCmd) -> plant.WheelCmd:
        return jnp.array(torque)

    return command


def drift(df):
    """Largest change of total momentum, relative to the start."""
    h = momentum(df)
    return np.linalg.norm(h - h[0], axis=1).max() / np.linalg.norm(h[0])


TUMBLE = np.array([0.02, -0.01, 0.03])  # rad/s, far faster than Kepler ever turns


def test_free_spin_keeps_momentum():
    """One hour, nothing pushing, at the step the flights use."""
    dt = p.GUIDE_PERIOD / 2
    assert drift(simulate(3600, dt, rate=np.array([2e-4, -1e-4, 3e-4]))) < 1e-12


def test_free_spin_drift_is_only_the_time_step():
    """RK4 should gain about 16 times for each halving, down to rounding."""
    d = [drift(simulate(3600, dt, rate=TUMBLE)) for dt in (4.0, 2.0, 1.0)]
    assert d[0] > 12 * d[1] > 144 * d[2]


def test_drift_with_running_motors_is_second_order():
    def wobble(dt):
        @el.system
        def command(
            tick: el.Query[el.SimulationTick], q: el.Query[plant.WheelCmd]
        ) -> el.Query[plant.WheelCmd]:
            t = tick[0] * dt
            torque = 0.02 * jnp.array([jnp.sin(t / 20), jnp.cos(t / 33)])
            return q.map(plant.WheelCmd, lambda _: torque)

        return command

    d = [drift(simulate(3600, dt, before=wobble(dt), rate=TUMBLE)) for dt in (2.0, 1.0, 0.5)]
    assert d[0] / d[1] == pytest.approx(4, rel=0.1) and d[1] / d[2] == pytest.approx(4, rel=0.1)
    assert d[2] < 1e-5


def test_momentum_check_notices_a_missing_wheel_term(monkeypatch):
    """Without the torque of the turning wheels, as in Elodin PR 1185, it must fail."""

    def wrong(dt, axes=plant.AXES):
        @el.map
        def effector(force: el.Force, pos: el.WorldPos, motor: plant.WheelTorque) -> el.Force:
            return force + el.SpatialForce(torque=pos.angular() @ (-axes @ motor))

        return effector

    good = drift(simulate(600, 1.0, rate=TUMBLE))
    monkeypatch.setattr(plant, "body_torque", wrong)
    assert drift(simulate(600, 1.0, rate=TUMBLE)) > 0.1 > 1e5 * good


def test_motor_torque_is_internal():
    df = simulate(60, 0.01, before=constant_motor([0.02, 0.01]))
    h = momentum(df)
    speed = column(df, "wheel_speed")
    assert speed[-1, 0] - speed[0, 0] > 30
    assert np.linalg.norm(h - h[0], axis=1).max() / np.linalg.norm(h[0]) < 1e-5


def test_jet_impulse_without_wheel_spin():
    @el.system
    def pulse(  # ticks count from 1
        tick: el.Query[el.SimulationTick], jets: el.Query[plant.JetTorque]
    ) -> el.Query[plant.JetTorque]:
        torque = jnp.where(tick[0] <= 20, 1.9, 0.0) * jnp.array([1.0, 0.0, 0.0])
        return jets.map(plant.JetTorque, lambda _: torque)

    df = simulate(0.1, 0.001, before=pulse, wheel_speed=np.zeros(2))
    rate = column(df, "world_vel")[-1, 0] * p.ARCSEC
    # primer: a 20 ms pair on the launch cylinder gives 8.173 arcsec/s
    assert rate == pytest.approx(8.173, rel=5e-3)


def test_roll_settles_at_the_predicted_rate():
    """With tilted wheel axes a roll impulse gives a step, not a constant rate."""
    import replay

    impulse = 3e-3
    df = simulate(
        400,
        0.02,
        before=replay.hold_pointing,
        rate=np.array([impulse / p.JX, 0.0, 0.0]),
    )
    roll = column(df, "pointing_error")[:, 0]
    hz = p.AXIS_Z * p.ROTOR_INERTIA * (SPIN[0] - SPIN[1])
    step = impulse / (p.TILT * hz) * p.ARCSEC
    assert roll[-1] == pytest.approx(step, rel=0.03)
    t63 = np.argmax(roll > step * (1 - np.exp(-1))) * 0.02
    assert t63 == pytest.approx(p.JX / (p.TILT * hz), rel=0.05)


@pytest.mark.parametrize("ticks", [2, 13, 104])
def test_valves_deliver_the_whole_pulse(ticks):
    """Same impulse and fuel however the guide frame is cut up."""
    dt = p.GUIDE_PERIOD / ticks

    @el.system
    def ask(tick: el.Query[el.SimulationTick], q: el.Query[plant.JetCmd]) -> el.Query[plant.JetCmd]:
        on = jnp.where(tick[0] <= ticks, 100.0, 5.0)  # 5 ms is too short to open
        return q.map(plant.JetCmd, lambda _: jnp.array([on, 0.0, 0.0, 0.0]))

    @el.dataclass
    class Tank(el.Archetype):
        jet_cmd: plant.JetCmd
        fuel_used: plant.FuelUsed

    world = el.World()
    plant.spawn(world, np.zeros(2), np.zeros(3), extra=[Tank(jnp.zeros(4), jnp.zeros(()))])
    system = ask | plant.valves(dt, ticks, np.ones(4)) | plant.dynamics(dt) | plant.measure
    sim = world.build(system, simulation_rate=1 / dt)
    sim.run(3 * ticks, show_progress=False)
    df = sim.history(["kepler.world_vel", "kepler.fuel_used"])
    impulse = column(df, "world_vel")[-1, 0] * p.JX
    assert impulse == pytest.approx(p.ROLL_JET * 0.1, rel=1e-6)
    assert column(df, "fuel_used")[-1] == pytest.approx(100 * p.JET_GRAMS_PER_MS, rel=1e-9)
