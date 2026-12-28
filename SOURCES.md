# Sources

Starting point: the primer in https://github.com/elodin-sys/elodin/issues/1080

## Flight data

All from MAST, https://archive.stsci.edu. `evidence/fetch.py` has the exact
files, byte ranges and hashes.

- Pointing errors and wheel speeds: K2 ancillary engineering data, described in
  KSCI-19150-001
- Guide star centroids: FGS data, described in KSCI-19112-002
- Star centroids, brightness and pixel masks: K2 long cadence light curves,
  campaigns 5 and 18

## Numbers

| Value | Source |
| --- | --- |
| Launch mass 1052.4 kg, diameter 2.7 m, height 4.7 m | Kepler launch press kit, JPL, 2009 |
| Boresight and roll of each campaign | K2 Handbook KSCI-19116-003, table 2 |
| Control bandwidth 0.05 Hz | K2 Handbook 2.1.4 |
| 3.98 arcsec per science pixel | K2 Handbook figure 5 |
| Wheel torque limit 0.2 N m | Larson et al. 2014, AIAA 2014-1882, p. 6 |
| Momentum bias along Z | NESC-RP-13-00856, p. 50 |
| Rotor inertia | Ithaco Type B table (1996) in NASA 19980004694, table 6.20 |
| Guide star positions and brightness | Primer table, directions computed from the catalogue |
| 1.92 arcsec per guide pixel, 35 pixel aperture | Kepler Instrument Handbook KSCI-19033, FGSM KSCI-19112-002 |
| 1 N thrusters, 20 to 100 ms on time | K2 Handbook 2.1.2 and the primer |
| Exposure timing | FGSFRPER and NUMFGSFP in the raw headers, 0.5189 s readout from the primer |
| Sun distance and direction | JPL Horizons, target -227, centre 500@10, JD TDB 2457160.5 and 2458270.5 |

### Shape and wheels, found in the second round

| Value | Source |
| --- | --- |
| Spin axes of wheels 1 and 3: (0.574, 0.485, 0.660) and (0.574, 0.485, -0.660) | Kinzbrunner, "Analysis of science attitudes for K2 planet hunter mission", Naval Postgraduate School, 2015, table 10. It quotes Putnam and Wiemer, AAS 14-102 (Ball), which I could not read myself |
| Solar panel areas, directions and places | Measured from the solar array part of NASA's "Kepler 1-33 scale" model, NASA 3D Resources |
| Bus and sunshade areas and places | Same model, base and sun shield parts |
| Total panel area 10.2 m^2, four panels | Launch press kit. The model's panels add up to 10.8 m^2, edges included |
| Ball's own solar torque plots, for comparison | Kinzbrunner 2015, figures 51 to 53 |
| Kepler's place through campaign 5 | JPL Horizons, target -227, centre 500@10, query in `evidence/fetch.py` |

NASA says the model is "roughly at 1/33 scale" and that parts were thickened for
printing, so sizes from it are good to a few percent at best. I said earlier that the
wheel axes were never published. That was wrong.

## Fitted here

From the first two days of the campaign 5 window (`evidence/fit_roll.py`):

- tilt of the direction the wheels cannot push, 1.143
- roll torque, -5.6e-8 N m, held constant
- Z torque from sunlight, -5.7e-5 N m

From the first half of campaign 5 (`evidence/fit_sun.py`), not used by the simulation
yet:

- reflectivity of all sunlit surfaces, 0.43, mirror-like
- centre of mass 1.02 m from the bottom of the bus. It moves to 0.78 m if the rotor
  inertia is 20 percent larger, while the reflectivity stays the same

From other parts of campaign 5:

- roll thruster torque, 0.05 N m. The primer's 1.9 N m would move this model 280
  to 430 arcsec in its shortest pulse, flight corrections are 20 to 35
- wheel momentum before and after a refill, 15.6 and 25.1 N m s
- guide star noise, from the change between frames in the one hour burst
- width of a science star, 0.64 pixel (`evidence/light.py`), from one star
- motor noise, set to match the Z wobble. Roll and Y come out steadier than
  flight, about 0.1 against 0.3 and 0.04 against 0.06 arcsec

The tilt depends on the assumed inertia and rotor inertia. Only their
combination is measured.

From campaign 18, for the final test only (`evidence/fit_campaign.py`): wheel
speeds at the start, Z torque, roll torque and guide star noise.

## Assumed

- In `sunlight.py`: one reflectivity for every surface, no diffuse light, no surface
  shading another, no high gain antenna, and no heat radiated by the spacecraft.
- Inertia of a uniform cylinder. No inertia tensor was published.
- Rotor inertia of a standard Type B wheel. Kepler's were modified.
- Z part of the wheel axes, sqrt(2/3), from the primer.
- Damping ratio 0.7 of the pointing loop.
- Star tracker noise 3 arcsec and alignment error about 14 arcsec. Larson et al.
  describe the alignment problem but give no size.
- No gyro in the flight program, since no noise figures were found.
- Thruster leak of the momentum pair into roll, valve delay, off time and
  specific impulse 215 s, from the primer.
- In campaign 5 roll torque swings by 30 percent over two days, about the
  spread seen between quiet stretches.
- All limits and waiting times in `flight/`. Kepler's were not published.
- Every fault in `main.py`.
