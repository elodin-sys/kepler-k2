# Kepler K2: keep the stars still

In 2013 the Kepler telescope had lost two of its four reaction wheels. NASA kept it
working as K2 by balancing it against sunlight and firing thrusters now and then to
undo the slow roll that was left.

This is a simulation of that spacecraft in [Elodin](https://github.com/elodin-sys/elodin),
with my own flight program pointing it. The physics is checked against the flight
records. It answers issue
[#1080](https://github.com/elodin-sys/elodin/issues/1080).

![Campaign 18 in the Elodin editor](images/campaign18.png)

The first 18.6 hours of campaign 18. White is the real Kepler, orange is this flight
program in the same sunlight. They correct at different times because they decide for
themselves. The purple star is near the edge of the field and loses light as the
telescope rolls. The one in the centre does not.

## Run it

You need the Elodin 0.23 command line tools and Python 3.13.

```sh
pip install -r requirements.txt
K2_HOURS=6.5 K2_TICKS=2 ELODIN_DB_PATH=dbs/short elodin run main.py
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

For the comparison with the real spacecraft, download the flight records (62 MB):

```sh
python evidence/fetch.py
ELODIN_DB_PATH=dbs/replay elodin run replay.py
pytest
```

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

## Results

These numbers are from the first version, which used fitted torques and assumed wheel
axes. The model has changed since and they have not all been run again.

**The model against the flight.** I fitted three numbers on the first two days of a
four day window. Roll was then within 0.9 arcsec rms on those days and 5.1 on the two
days it had not seen. The sizes of the thruster corrections are taken from the
record, not predicted.

![Replay of campaign 5](images/replay.png)

**My flight program**, simulated:

| | Skip or fire | Fixed schedule |
| --- | --- | --- |
| Campaign 5, 2 days: good exposures | 99.53 % | 99.18 % |
| fuel | 18.5 g | 18.2 g |
| Campaign 18, 4 days: good exposures | 99.48 % | 99.13 % |
| fuel | 33.6 g | 33.5 g |
| mean shift at the edge | 0.38 pixel | 0.18 pixel |

Good means less than 1.4 pixels of shift, 8 degrees from the centre, counted from the
first exposure. These runs use 2 physics steps per guide frame. A two day run at
1 kHz gave the same decisions and a worst shift within 0.002 pixel. The controller and the limits were fixed before the campaign 18 run,
see [FINAL_TEST.md](FINAL_TEST.md).

**Skipping corrections did not pay off.** A refill costs about 17 g and a correction
about 0.05 g, so there is almost no fuel to save, and the stars move twice as much. In
20 varied spacecraft skipping gave more exposures per gram in 15, by 0.5 % in the
middle case. I would fly the fixed schedule.

**Faults.** With one guide star dark, dim or shifted, science goes on. With all four
dark for 6 minutes it is back 3.7 minutes after they return. After a hard kick it
takes 7.6 minutes.

**Starlight.** A round spot on the real pixel mask, fitted on campaign 5, follows the
recorded brightness of an edge star in campaign 18 with correlation 1.00, but the
change is 18 % too small. It does not explain the star at the centre.

## Limits

- Kepler's inertia was not published, and the thruster directions are only known from a
  3D model. What I assumed and fitted is in [SOURCES.md](SOURCES.md).
- Roll jitter is about 0.1 arcsec here and 0.3 in flight.
- The guide camera gives star positions with noise, not pixel images.
- There is no gyro, since I found no noise figures for it.
- The roll torque in campaign 18 was only a quarter stronger than in campaign 5, so it
  was not a hard test. It was not blind either: I had seen some of its data before.
- I did not do the hardware test, the wrong sign antenna case of campaign 11 or the
  failed pointing before K2 that the issue suggests.
- `sweep.py` runs many flights on Modal and costs money.

## License

This project is licensed under the [Apache License, Version 2.0](./LICENSE-APACHE2) and
[MIT License](./LICENSE-MIT).
