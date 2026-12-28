# Second round: sunlight from physics

Written on 28 December 2026, before the new model was fitted to anything. The first
test, on 24 December, is kept further down.

## What is fitted

Three numbers, on campaign 5 only, MJD 57139 to 57176 (27 April to 3 June 2015):

1. reflectivity, one value for every surface, mirror-like
2. how far the centre of mass is along the telescope
3. how far it is to the side, along Z

Panel shapes, wheel axes and the Sun's direction come from SOURCES.md and are not
fitted. The data is the wheel momentum and the roll drift in the quiet stretches
between chances to fire. Wheel refills are left out.

## Checks inside campaign 5

On the second half, MJD 57176 to 57214, which the fit does not use:

1. Z torque within 3e-6 N m rms, and closer than the old constant.
2. The Sun angle where Z torque is largest within 5 degrees of flight.
3. Roll torque: right sign in at least 80 % of the stretches, and a smaller rms
   error than both the old constant and no roll torque at all.

## Campaign 18

Written and committed before the run. Everything below is frozen in that commit.

**Frozen:** `sunlight.py`, `predict.py`, `params.py`, `thrusters.py`, `campaigns.py`,
`sun.json`, `plant.py`, `main.py`, everything in `flight/`, and the comparison in
`evidence/compare.py` and `evidence/sun_record.py`.

**What the prediction uses:** the Sun's direction from Horizons, the campaign 18
pointing from the K2 Handbook, the two numbers fitted on campaign 5 (reflectivity 0.427
and centre of mass 1.016 m), and the published wheel axes. Guide star noise is the
campaign 5 value. The wheel speeds at the start are read from the campaign 18 record.
That is a starting point, not a torque. `tests/test_blind.py` fails if the prediction or
the simulation opens a flight record, or if the old campaign 18 table comes back.

**Step 1, the torque.** `python predict.py 18`, commit the file it writes, and only then
`python -m evidence.compare 18`. Window: 1 to 5 June 2018. Success is:

1. Mean Z torque within 10 % of flight.
2. Mean roll torque with the right sign and within a factor of two.

I expect the first to have a fair chance and the second to fail. The model already gets
roll wrong in campaign 5, and campaign 18 used the other antenna, whose heat changes roll.

**Step 2, the flight.** `main.py`, four days, seed 18, 2 physics steps per guide frame,
skip or fire rule, with every torque predicted. Success is:

1. First exposure within 60 minutes.
2. At least 95 % of exposures after lock good, less than 1.4 pixels at the edge.
3. Guide stars never lost.
4. Wheels below 5200 rpm.
5. No more than 52 g of hydrazine.

The predicted roll torque is probably too large, so this may be harder than the real
campaign was.

One run of each. No second try unless the software crashes. Whatever comes out is kept.

## Not blind

I had already seen the Z torque and roll drift of all of campaign 5, including that
the roll torque changes sign in the second half. I had also seen the campaign 18
values from the first round, which are still printed further down and in the git
history. The limits above were set knowing this. What the code
can show is that the prediction does not use them.

## Result inside campaign 5

28 December 2026, `python -m evidence.fit_sun`, 151 stretches fitted and 154 held out.

**The planned fit failed.** Reflectivity ran to its upper end, 1.0, which is not
believable for solar panels.

| Check on the second half | Planned fit | Limit |
| --- | --- | --- |
| Z torque, rms miss | 3.56e-6 N m | 3e-6, not met |
| the old constant misses by | 6.50e-6 N m | |
| Sun angle of the largest Z torque | 1.6, flight 6.7 degrees | within 5, just missed |
| Right sign of roll torque | 100 % | 80 %, met |
| Roll torque, rms miss | 318e-9 N m | old constant 145e-9, no torque 97e-9, not met |

**Then I fitted the Z torque alone.** This was not in the plan. I did it after seeing
that roll was pulling the fit off.

| | Z alone |
| --- | --- |
| reflectivity | 0.43 |
| centre of mass, from the bottom of the bus | 1.02 m |
| Z torque miss, fitted half | 0.36e-6 N m |
| Z torque miss, second half | 0.72e-6 N m, about 2 % |
| Sun angle of the largest Z torque | 7.4, flight 6.7 degrees |

So the shape of the spacecraft and the Sun's direction explain the Z torque.

**Roll is not explained.** The model says the roll torque should change by about
1000e-9 N m over the campaign. Flight changed by less than 200e-9. The reason it is so hard:
turning the Sun by 0.1 degree changes the model's roll torque by 70 to 90e-9 N m, more
than the whole torque seen in the first half. The angles of the panels are not known
that well, and heat from the electronics pushes too (K2 Handbook 2.1.5). All
of NASA's 3D model, with its uneven bus, did not do better.

## Result on campaign 18

28 December 2026, after the plan was committed. One run of each step, no crash, and no
frozen file changed. The prediction was committed before it was compared.

**Step 1, the torque.** One limit met, one not.

| Mean over four days | Flight | Predicted | Limit |
| --- | --- | --- | --- |
| Z torque | -42.3e-6 N m | -42.9e-6 N m, 1.4 % off | 10 %, met |
| Roll torque | -57e-9 N m | -198e-9 N m, 3.4 times too large | factor of two, not met |

The Z limit was too easy. The campaign 5 mean of the same length, -46.1e-6, is 9 % off and
would have passed too. The model is about six times closer than that, and it also gets the
slow rise, a little too steep.

Roll fails as expected. The sign is right, but the same model has the wrong sign in the
campaign 5 window, so that is not evidence that it works.

**Step 2, the flight,** with every torque predicted. All five limits met.

| Limit | Result |
| --- | --- |
| First exposure within 60 min | 7.8 min |
| 95 % good after lock | 96.8 % |
| Guide stars never lost | 0 losses |
| Wheels below 5200 rpm | 4837 rpm |
| At most 52 g | 33.0 g |

The run made 14 roll corrections and 2 wheel refills. The shift at the edge was 0.46 pixel
on average and 1.93 at worst. Every exposure over 1.4 pixels was in the first 5.8 hours,
when roll went from 4 to -54 arcsec. After the first correction it stayed within 31.

This says the controller copes with a roll torque 3.4 times too large. It does not say
the simulation flew like the real campaign 18, because the roll torque was wrong. 30 of
the 33 g went into the refills, and that depends on the assumed thruster leak.

## A mistake found afterwards

While preparing the next test I found that the roll torque measured from flight was wrong in
the stretches after a wheel refill. About an hour in there is one more roll correction, and the
straight line was fitted across it. The fit now starts after the last jump. The numbers above
are the corrected ones. Before, the roll torque of campaign 18 was -56.1e-9 instead of -57.5e-9,
and the roll misses in campaign 5 were 323, 143 and 94e-9 instead of 318, 145 and 97e-9. No
prediction, fitted number for the Z torque, or pass or fail changed.

## Forecast of roll, 5 to 9 June 2018

Written before these four days of the flight record were downloaded. `sunlight.py` cannot
predict the roll torque, so this asks a smaller question: if it is measured for four days, how
well does the simulation say where roll goes in the next four?

**Known:** mean roll torque of 1 to 5 June, -57.5e-9 N m, and the Z torque from `sunlight.py`.
For each stretch between corrections, its start time, its length, and the wheel speeds at its
start. The archive has no thruster log, so the corrections themselves are not predicted.

**Predicted:** the change in roll from start to end of each stretch, by `plant.py`
(`evidence/forecast.py`). Sunlight slows the wheels, so roll should drift faster and faster
until the next refill.

**Success:**

1. rms error of the change at most 5 arcsec, 0.18 pixel at the edge of the field.
2. Smaller than assuming no drift.
3. Smaller than assuming the mean drift rate of 1 to 5 June, which needs no physics.

The same method on the 17 blocks of four days in campaign 5 had a median error of 3.3 arcsec,
against 3.7 for the constant rate and 15.4 for no drift. It beat the constant rate in 15 of the 17,
so I expect the third check to be close. It fails badly when the torque changes sign, 17.7 arcsec
in the worst block. One run.

**Result.** 28 December 2026, 16 stretches, one run.

| rms error of the change in roll | |
| --- | --- |
| simulation | 2.4 arcsec, limit 5, met |
| no drift | 11.0 arcsec, beaten |
| constant drift rate | 2.7 arcsec, beaten, but only just |

The last check is close to a tie. The simulation was nearer than the constant rate in 7 of the
16 stretches. It did well on the first day, when the wheels were slow and roll drifted faster, and
then said too much drift near the end, when the real torque got weaker. What this shows is that a
measured roll torque stays useful for about four days. It says little about the effect of wheel
speed.

## Skip or fire against the fixed schedule

Written before the runs. The first round compared them with the old thrusters, so this repeats
it with the new model.

**Runs:** 20 varied spacecraft (`K2_DRAW` 1 to 20, seed the same number), campaign 5, 48 hours, 2
physics steps per guide frame. Each flies twice, once with each rule, with the same spacecraft
and the same noise. `python sweep.py sweep`.

**Analysis:** `evidence/paired.py`, the mean of the 20 differences with a 95 % t interval.

- Fuel is the main question. I will say that skipping saves fuel only if the whole interval is
  below zero.
- Then the good exposures after lock, the shift at the edge, and the number of corrections.
- Failed runs are reported. A pair with a failed run is left out.

I have seen the first round, so I expect no fuel saving, a few tenths of a percent more
exposures, and more shift. One sweep.

**Result.** 28 December 2026, 40 runs, none failed, 20 whole pairs.

| Skip or fire minus fixed | Mean difference, 95 % interval |
| --- | --- |
| Fuel | -0.01 +- 0.15 g, of about 17.2 g |
| Good exposures after lock | +0.38 +- 0.03 %, 99.55 against 99.17 |
| Mean shift at the edge | +0.18 +- 0.04 pixel, 0.32 against 0.14 |
| Roll corrections in 48 hours | -5.8 +- 0.5, 1.2 against 7.0 |

**Skipping does not save fuel that this test can see.** The interval has zero in it. If there is a
saving it is below about 0.15 g in 48 hours, 1 %. Nearly all fuel goes into the wheel refills,
which both rules do. How much a refill costs rests on the assumed thruster leak.

Skipping gives a little more observing time, about 100 exposures in 13000, and a bit more than
twice the motion. No run lost its guide stars. The spread of the 20 spacecraft is my guess, so the
intervals are about these spacecraft and not about the real Kepler.

---

# First round: Campaign 18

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
