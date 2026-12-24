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
