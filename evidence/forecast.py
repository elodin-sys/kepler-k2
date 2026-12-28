"""Predict where roll goes in the four days after a measured window.

    python -m evidence.forecast 18

The roll torque is the mean measured in the first four days. The simulated spacecraft
then flies every stretch between two corrections of the next four, all at once, from the
wheel speeds flight had at the start of each. FINAL_TEST.md has the limits.
"""

import sys

import elodin as el
import numpy as np

import params as p
import plant
import sunlight
from evidence.records import ARCSEC
from evidence.sun_record import quiet, sun_vectors, table
from replay import hold_pointing

DT = 0.5  # s. A step of 0.1 changes the answer by less than 0.01 arcsec
FILES = {5: ("c5_full", "c5_full"), 18: ("c18", "c18_next")}
START = {5: 57160.0, 18: 58270.0}
DAYS = 4.0


def sky(campaign, mjd):
    days, far, sun = sun_vectors(campaign)
    s = np.array([np.interp(mjd, days, sun[:, i]) for i in range(3)])
    return s / np.linalg.norm(s), np.interp(mjd, days, far)


def fly(starts, dt=DT):
    """Change in roll in arcsec for each (rpm of both wheels, torque, seconds)."""
    world = el.World()
    for i, (rpm, torque, _) in enumerate(starts):
        plant.spawn(world, np.array(rpm) * p.RPM, torque, name=f"k{i}")
    system = hold_pointing | plant.dynamics(dt) | plant.measure
    sim = world.build(system, simulation_rate=1 / dt)
    sim.run(round(max(s for *_, s in starts) / dt), show_progress=False)
    names = [f"k{i}.pointing_error" for i in range(len(starts))]
    df = sim.history(names)
    return np.array([df[n].to_list()[round(s / dt)][0] for n, (*_, s) in zip(names, starts)])


def ends(roll):
    """Change in roll in arcsec, from the first six minutes to the last six."""
    return (roll[-9:].mean() - roll[:9].mean()) * ARCSEC


def forecast(campaign, first=None):
    """Hours, then the change in roll of each stretch: flight, model, constant rate."""
    learn, test = FILES[campaign]
    first = START[campaign] if first is None else first
    before, after = (first, first + DAYS), (first + DAYS, first + 2 * DAYS)
    push = table(learn, before)[2].mean()
    known = list(quiet(learn, before))
    rate = sum(ends(r) for _, r, *_ in known) / sum(t[-5] - t[4] for t, *_ in known)

    hours, flight, starts = [], [], []
    for t, roll, tw, speed, a, b in quiet(test, after):
        sun, far = sky(campaign, after[0] + (a + b) / 2 / 86400)
        z = sunlight.torque(sun, far, sunlight.FITTED)[2]
        half = np.interp(t[4], tw, speed) / 2
        starts.append(((half, -half), np.array([push, 0.0, z]), t[-5] - t[4]))
        hours.append(a / 3600)
        flight.append(ends(roll))
    lengths = np.array([s for *_, s in starts])
    return np.array(hours), np.array(flight), fly(starts), rate * lengths, push


def rms(x):
    return np.sqrt(np.mean(x**2))


def main(campaign):
    hours, flight, model, constant, push = forecast(campaign)
    print(f"roll torque from the first four days {push:.3e} N m")
    print("hours after the first window, change in roll in arcsec: flight, model, constant rate")
    for row in zip(hours, flight, model, constant):
        print("{:6.1f} {:8.1f} {:8.1f} {:8.1f}".format(*row))
    miss, simple, still = rms(flight - model), rms(flight - constant), rms(flight)
    print(f"rms error: model {miss:.2f}, constant rate {simple:.2f}, no drift {still:.2f} arcsec")
    for name, ok in (
        ("at most 5 arcsec", miss <= 5),
        ("better than no drift", miss < still),
        ("better than the constant rate", miss < simple),
    ):
        print(f"  {name}: {'met' if ok else 'not met'}")


if __name__ == "__main__":
    main(int(sys.argv[1]))
