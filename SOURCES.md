# Sources

Starting point: the primer in https://github.com/elodin-sys/elodin/issues/1080

## Flight data

All from MAST, https://archive.stsci.edu. `evidence/fetch.py` has the exact
files, byte ranges and hashes.

- Pointing errors and wheel speeds: K2 ancillary engineering data, described in
  KSCI-19150-001
- Guide star centroids: FGS data, described in KSCI-19112-002
- Star centroids: K2 long cadence light curves, campaigns 5 and 18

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
| Exposure timing | FGSFRPER and NUMFGSFP in the raw headers, 0.5189 s readout from the primer |
| Sun distance and direction | JPL Horizons, target -227, centre 500@10, JD TDB 2457160.5 and 2458270.5 |

## Fitted here

From the first two days of the campaign 5 window (`evidence/fit_roll.py`):

- tilt of the direction the wheels cannot push, 1.143
- roll torque, -5.6e-8 N m, held constant
- Z torque from sunlight, -5.7e-5 N m

The tilt depends on the assumed inertia and rotor inertia. Only their
combination is measured.

## Assumed

- Inertia of a uniform cylinder. No inertia tensor was published.
- Rotor inertia of a standard Type B wheel. Kepler's were modified.
- Z part of the wheel axes, sqrt(2/3), from the primer.
- Damping ratio 0.7 of the pointing loop.
