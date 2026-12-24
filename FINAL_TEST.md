# Final test: Campaign 18

Written before the run. The controller was tuned on campaign 5 only.

## Frozen

Everything in `flight/`, and the numbers it reads from `params.py`. The commit
that adds this file is the frozen version. Only the four guide star positions are
new to the flight program, as they would be for a real campaign.

## The spacecraft it meets

Same body, wheels, thrusters and noise model as campaign 5. From the campaign 18
flight record, 1 to 5 June 2018, measured with `evidence/fit_campaign.py`:

- wheel speeds at the start
- Z torque
- roll torque in each stretch between corrections, straight lines in between
- guide star noise

This is where the different antenna and its heat come in. The tilt is not fitted
again.

## Run

Four days, seed 18, 2 physics ticks per guide frame. In a 48 hour campaign 5 run
that step gave the same mode changes as 104 ticks and a worst edge shift within
0.002 pixel. One run with the skip or fire rule, and one with the fixed schedule on
the same noise. No second try unless the software crashes.

## Limits

1. First exposure within 60 minutes.
2. At least 95 % of exposures after lock good, meaning less than 1.4 pixels of
   shift 8 degrees from the centre (primer).
3. Guide stars never lost.
4. Wheels below 5200 rpm (primer).
5. No more than 52 g of hydrazine, twice the worst 48 hour run in the campaign 5
   sweep.
6. Roll estimate within 0.5 arcsec rms of the truth.

Reported but not a limit: exposures and fuel against the fixed schedule, light
from the edge star, and drift next to the real spacecraft.

## Not blind

The primer prints some campaign 18 numbers. I also looked at campaign 18 roll drift
and settling while working out the roll model. The controller was not tuned on them.

# Result

Run on 24 December 2026, after the commit above. Nothing in `flight/` or
`params.py` changed. The first launch crashed before the first step because a file
was not uploaded, so it was started again. An earlier local start was stopped
before it gave any result.

| Limit | Skip or fire | Fixed schedule |
| --- | --- | --- |
| First exposure within 60 min | 6.8 min | 6.8 min |
| 95 % good after lock | 99.48 % | 99.13 % |
| Guide stars never lost | 0 losses | 0 losses |
| Wheels below 5200 rpm | 4847 rpm | 4847 rpm |
| At most 52 g | 33.6 g | 33.5 g |
| Roll estimate within 0.5 arcsec | 0.02 arcsec | 0.02 arcsec |

All limits passed. Also:

| | Skip or fire | Fixed schedule |
| --- | --- | --- |
| Roll corrections, wheel refills | 5, 2 | 14, 2 |
| Shift at the edge, mean and worst | 0.38, 0.93 pixel | 0.18, 0.75 pixel |
| Good exposures per gram | 1565 | 1564 |
| Edge star light, standard deviation | 3.2 % | 1.5 % |

The light numbers use the roll at the start and end of each quiet stretch and a
straight line between. The real star varied by 2.6 % in the same days, after slow
changes were taken out.

Skipping corrections saved no fuel, because nearly all of it goes into the wheel
refills. It gave 0.4 % more exposures and twice the motion. For this star the fixed
schedule is the better choice.

## How hard was it?

Not very. The measured roll torque was about -70e-9 N m, against about -55e-9 in
campaign 5: same sign, a quarter stronger. Kepler's team had already corrected the
pointing for the other antenna. The campaign 5 sweep, with torque up to 1.5 times
and reversed, covers a wider range than this test.
