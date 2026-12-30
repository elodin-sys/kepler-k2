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

### Shape and wheels, found in the second round

| Value | Source |
| --- | --- |
| Spin axes of wheels 1 and 3: (0.574, 0.485, 0.660) and (0.574, 0.485, -0.660) | Kinzbrunner, "Analysis of science attitudes for K2 planet hunter mission", Naval Postgraduate School, 2015, table 10. It quotes Putnam and Wiemer, AAS 14-102 (Ball), which I could not read myself |
| Solar panel areas, directions and places | Measured from the solar array part of NASA's "Kepler 1-33 scale" model, NASA 3D Resources |
| Bus and sunshade areas and places | Same model, base and sun shield parts |
| Total panel area 10.2 m^2, four panels | Launch press kit. The model's panels add up to 10.8 m^2, edges included |
| Places and directions of the eight thrusters | Measured from the "Kepler (A)" model, NASA 3D Resources. The press kit confirms eight 1 N thrusters on the +Y and -Y sides |
| Ball's own solar torque plots, for comparison | Kinzbrunner 2015, figures 51 to 53 |
| Kepler's place around the Sun, campaigns 5 and 18 | JPL Horizons, target -227, centre 500@10, query in `evidence/fetch.py` |
| Mass of the bus and the photometer, 562.7 and 478 kg | Launch press kit. Used only for the range of roll inertia in `evidence/roll_settling.py` |

NASA says the model is "roughly at 1/33 scale" and that parts were thickened for
printing, so sizes from it are good to a few percent at best. I said earlier that the
wheel axes were never published. That was wrong.

### Focal plane view

| Value | Source |
| --- | --- |
| Focal length 1399.20 mm, field 16.1 degrees across | Kepler Instrument Handbook KSCI-19033, 3.1 and table 3 |
| Science pixel 27 microns | Same handbook, table 7. With the focal length it gives 3.980 arcsec, the published plate scale |
| Star places, proper motions and VT magnitudes | Tycho-2, Hog et al. 2000, A&A 355, L27, VizieR I/259. `field.json` keeps the 309 stars brighter than VT 8.5 |
| Circle of 1.4 pixels | Van Cleve et al. 2016, PASP 128, 075002, section 1: the edge of the field stays within 1.4 pixels, 5.6 arcsec, for 95 % of a campaign. Achieved, not required |
| One star brighter than magnitude 7 per 2.6 square degrees, for a test | van der Kruit, arXiv 2208.13496 |

## Fitted here

From the first half of campaign 5 (`evidence/fit_sun.py`):

- reflectivity of all sunlit surfaces, 0.43, mirror-like
- centre of mass 1.02 m from the bottom of the bus. It moves to 0.78 m if the rotor
  inertia is 20 percent larger, while the reflectivity stays the same

From other parts of campaign 5 (wheel speeds at the start of campaign 18 are read from its own
record):

- wheel momentum before and after a refill, 12.6 and 20.3 N m s
- guide star noise, from the change between frames in the one hour burst
- width of a science star, 0.64 pixel (`evidence/light.py`), from one star
- motor noise, set to match the Z wobble

Measured in campaign 5 and played back, not predicted: the roll torque from sunlight.
The model in `sunlight.py` cannot give it, see FINAL_TEST.md.

No longer fitted: the tilt of the direction the wheels cannot push, which now comes
from the published wheel axes (1.18, it was 1.143), and the torque of the roll
thrusters, which now comes from where they sit (0.035 N m, it was 0.05).

## Assumed

- In `sunlight.py`: one reflectivity for every surface, no diffuse light, no surface
  shading another, no high gain antenna, and no heat radiated by the spacecraft.
- Inertia of a uniform cylinder. No inertia tensor was published. It makes roll settle
  23 percent slower than flight (`evidence/roll_settling.py`). I left it, since changing it
  would be a fit.
- Rotor inertia of a standard Type B wheel. Kepler's were modified.
- Damping ratio 0.7 of the pointing loop.
- Star tracker noise 3 arcsec and alignment error about 14 arcsec. Larson et al.
  describe the alignment problem but give no size.
- No gyro in the flight program, since no noise figures were found.
- Thruster valve delay, off time and specific impulse 215 s, from the primer.
- Leak of the momentum pair into roll, 0.034 N m, what one degree of error in the
  thruster directions would give.
- All roll pairs are equally strong and have no side torque. The model shows pairs from
  0.02 to 0.05 N m, but a one degree error changes that by as much as its own size.
- All limits and waiting times in `flight/`. Kepler's were not published.
- Every fault in `main.py`, and how much the 20 varied spacecraft differ.
- The telescope tube in the 3D view (`model.py`). It has no effect on the physics.
