# Kepler K2: keep the stars still

In 2013 the Kepler telescope had lost two of its four reaction wheels. NASA kept it
working as K2 by balancing it against sunlight and firing thrusters now and then to
undo the slow roll that was left.

This is a simulation of that spacecraft in [Elodin](https://github.com/elodin-sys/elodin),
with my own flight program pointing it. The physics is checked against the flight
records. It answers issue
[#1080](https://github.com/elodin-sys/elodin/issues/1080).

![Six hours of campaign 5 in the Elodin editor](images/editor.png)

Six and a half hours of campaign 5, with every pointing error drawn 1000 times too big.
Yellow points at the Sun, blue along the two wheels that still work, and pink along the
direction they cannot push. Sunlight slowly rolls the telescope (orange, the real Kepler is
white) and the guide stars drift with it, until one thruster pulse at 5.9 hours turns it
back. On the right is [what the telescope sees](#what-the-telescope-sees), half a minute before
that pulse.

The simulated and the real roll curve are about 1 arcsec apart here and split right after this
moment. That is not a bug: my flight program fires at 5.9 hours, the real Kepler fired at 8.9.

## Run it

You need the Elodin 0.23 command line tools and Python 3.13.

```sh
pip install -r requirements.txt
K2_HOURS=6.5 K2_TICKS=2 K2_POLICY=fixed ELODIN_DB_PATH=dbs/short elodin run main.py
elodin editor dbs/short
```

That takes about a minute and includes one roll correction. No download is needed.
To score it:

```sh
elodin-db export --format parquet --flatten --output dbs/out dbs/short
python score.py dbs/out
```

Without `K2_HOURS` and `K2_TICKS` it flies two days at 1 kHz. That took 10 to 13
minutes on a cloud machine.
`K2_CASE=faults` breaks guide stars and kicks the spacecraft. The other settings are
at the top of `main.py`.

For the comparison with the real spacecraft, download the flight records (169 MB):

```sh
python evidence/fetch.py
ELODIN_DB_PATH=dbs/replay elodin run replay.py
pytest
```

The markers over the camera pictures and the table of numbers need an Elodin newer than 0.23.0,
one that has [#1190](https://github.com/elodin-sys/elodin/pull/1190). I used the build of commit
`ef5d75f`. On 0.23.0 everything else works, the pictures just have no markers, and `main.py`
says so when it starts.

On a Mac, keep `dbs/` off exFAT drives. The databases get very large there.

## How it works

`plant.py` is the spacecraft: a rigid body, two wheels, thrusters and sunlight.
`detectors.py` turns its attitude into noisy guide star positions. `flight/` is a
separate process that gets only those, a rough star tracker and the wheel speeds, over
UDP, and sends back wheel torques and thruster times. It never sees the true attitude.

Two wheels can hold two axes. The third lies halfway between the roll axis and the Sun
side, so roll creeps under sunlight. Every 5.9 hours the flight program predicts the
roll at the next chance to fire and either corrects now or skips. When the wheels run
low it refills them with the thrusters.

## What the telescope sees

The right half of the editor is Kepler's focal plane, drawn by three `sensor_camera`s that turn
with the simulated spacecraft. The stars are the 309 brightest of the Tycho-2 catalogue in the
fields of campaigns 5 and 18, and the scale is Kepler's own, 3.98 arcsec per pixel.

- **Whole field**, 16 degrees. The boxes are where the four guide stars belong.
- **Boresight**, 6 pixels wide. The pink cross is where the middle of the field should be, the
  ring is where it is.
- **Guide star 1**, 3.2 pixels wide. The same for a star 6.7 degrees out. The blue dots are its
  places at the last full hours, up to six. Roll moves this one and leaves the boresight alone.

The green circle is 1.4 pixels. Real K2 kept the edge of the field within that for 95 % of a
campaign (Van Cleve et al. 2016). That is how well it did, not a requirement it had to meet. The
ring turns red outside it.

The table gives the pointing error in arcsec and pixels, the roll, and the hours since the
thrusters last fired. The markers come from `focal_plane.py`, the stars from the editor, so the
two check each other.

## Results

The tests and their limits are in [FINAL_TEST.md](FINAL_TEST.md), written before each run.
It also has the results of the first version, from 24 December.

| Question | Answer |
| --- | --- |
| Does the Sun's direction give the torque about Z? | Yes. Fitted on half of campaign 5, it was 1.4 % off in campaign 18 |
| Does it give the torque that rolls the telescope? | **No.** 3.4 times too large in campaign 18, wrong sign in part of campaign 5 |
| Do the wheel axes explain why roll settles in 40 to 50 s? | The cause and the effect of wheel speed, yes. The time is 23 % too long, since the inertia is not published |
| Do the thruster places explain the small corrections? | The size, yes. The exact torque, no |
| Can roll be forecast? | With roll torque measured for four days, the next four were 2.4 arcsec off per stretch. A constant drift rate did almost as well, 2.7 |

**Sunlight.** `sunlight.py` adds up the push on eleven flat surfaces. Two numbers are fitted,
how shiny they are and where the centre of mass is. The roll torque is about a thousandth of
the torque about Z. A panel angle wrong by 0.1 degree changes it by more than its own size. So
campaign 5 flies with the roll torque measured in flight. Campaign 18 flew with everything
predicted.

**Settling.** The wheels store momentum. When the body rolls, that pushes on Y, the wheels
push back, and because their axes are tilted they also slow the roll. It works like a brake.
`evidence/roll_settling.py` compares this with 90 corrections.

**Thrusters.** In NASA's 3D model the eight thrusters point almost at the telescope axis, so a
pair turns roll with about 0.035 N m. The primer's 1.9 N m would need pulses of 1 ms. Flight
used 20 to 100.

![Four days of campaign 5, model and flight](images/replay_physics.png)

Four days of campaign 5. White is flight and orange is the model, with perfect pointing. The
wheel speeds come from the sunlight model. Roll uses the mean torque measured on the first two
days. It is 3.7 arcsec off on those days and 13.3 on the next two, when the real torque got
weaker. The first version was closer, 0.9 and 5.1, because it fitted three numbers to this window. The
jumps are read from the record, not predicted.

**My flight program**, simulated:

| | Good exposures | Fuel | Limits |
| --- | --- | --- | --- |
| Campaign 18, 4 days, all torque predicted | 96.8 % | 33.0 g | all five met |
| Campaign 5, 2 days, 20 varied spacecraft, skip or fire | 99.55 % | 17.2 g | |
| the same, fixed schedule | 99.17 % | 17.2 g | |

Good means less than 1.4 pixels of shift, 8 degrees from the centre, counted from the
first exposure. In campaign 18 every blurred exposure was in the first 5.8 hours, before the
flight program had measured the drift.

**Skipping corrections did not pay off.** Over 20 pairs of runs it changed fuel by
-0.01 +- 0.15 g (95 % interval), because nearly all fuel goes into refilling the wheels. It gave
0.38 % more exposures and more than twice the motion. I would fly the fixed schedule.

**Checks on the simulation.** Total momentum in free spin stays the same to rounding error, and
the error falls with the time step as it should. The flight program sends the same commands, bit
for bit, with and without the flight records on disk. These runs use 2 physics steps per guide frame. A 6.5 hour
run at 1 kHz made the same decisions at the same times, with the same worst shift.

**Faults.** With one guide star dark, dim or shifted, science goes on. With all four
dark for 6 minutes it is back 4.1 minutes after they return. After a hard kick it
takes 8.6 minutes.

**Starlight.** A round spot on the real pixel mask, fitted on campaign 5, follows the
recorded brightness of an edge star in campaign 18 with correlation 1.00, but the
change is 18 % too small. It does not explain the star at the centre.

## Limits

- Kepler's inertia was not published, and the thruster directions are only known from a
  3D model. What I assumed and fitted is in [SOURCES.md](SOURCES.md).
- Roll jitter is about 0.1 arcsec here and 0.3 in flight.
- The guide camera gives star positions with noise, not pixel images.
- The focal plane view is an ideal pinhole camera. It has no lens distortion, no gaps between the
  detectors, no 13 degree turn of the detectors against the spacecraft and no shift of the stars
  from the spacecraft's motion. A star's size shows its brightness, not its true image.
- There is no gyro, since I found no noise figures for it.
- Sunlight physics does not explain the roll torque. Heat from the spacecraft pushes too, and
  I left it out.
- Campaign 18 was not a blind test. I had seen some of its data before. The code did not use
  it, and a test checks that.
- The fuel for a wheel refill depends on how much those thrusters leak into roll, which I
  assumed.
- I did not do the hardware test, the wrong sign antenna case of campaign 11 or the
  failed pointing before K2 that the issue suggests.
- `sweep.py` runs many flights on Modal and costs money.

## License

This project is licensed under the [Apache License, Version 2.0](./LICENSE-APACHE2) and
[MIT License](./LICENSE-MIT).
