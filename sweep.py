"""Fly many runs side by side on Modal. This costs money.

    python sweep.py pilot|main|sweep|final results.json

Elodin DB needs io_uring, which Modal's normal containers do not have, so each
run gets a VM sandbox. The simulator and the flight program take turns, so one
core is enough.
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import modal

RELEASE = "https://github.com/elodin-sys/elodin/releases/download/v0.23.0"
HERE = Path(__file__).parent
CODE = (
    "main",
    "params",
    "plant",
    "detectors",
    "optics",
    "focal_plane",
    "link",
    "schematic",
    "model",
    "thrusters",
    "score",
    "campaigns",
    "starlight",
    "sunlight",
)

# Elodin 0.23 for Linux wants glibc 2.39 and FFmpeg 6, which Ubuntu 24.04 has,
# and Python 3.13, which it does not.
image = (
    modal.Image.from_registry(
        "ubuntu:24.04",
        setup_dockerfile_commands=[
            "COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv",
            "RUN apt-get update && apt-get install -y ca-certificates",
            "ENV UV_PYTHON_INSTALL_DIR=/opt/python",
            "RUN uv venv --python 3.13 --seed /opt/venv",
            "ENV PATH=/opt/venv/bin:$PATH VIRTUAL_ENV=/opt/venv",
        ],
    )
    .apt_install(
        *("curl", "libasound2t64", "libudev1", "libwayland-client0", "libxkbcommon0"),
        *("libavcodec60", "libavdevice60", "libavutil58", "libswscale7"),
    )
    .pip_install("elodin==0.23.0", "numpy", "polars", "pyarrow", "scipy")
    .run_commands(
        *(
            f"curl -sL {RELEASE}/{name}.tar.gz | tar xz --strip-components=1 -C /usr/local/bin"
            for name in ("elodin-x86_64-unknown-linux-gnu", "elodin-db-x86_64-unknown-linux-musl")
        ),
        "ldd /usr/local/bin/elodin | grep 'not found' || true",
        "elodin --version",
    )
)
for name in CODE:
    image = image.add_local_file(HERE / f"{name}.py", f"/k2/{name}.py")
for name in ("stars.json", "sun.json", "field.json"):
    image = image.add_local_file(HERE / name, f"/k2/{name}")
for name in ("flight", "evidence"):  # code only, main.py runs without the flight data
    image = image.add_local_dir(HERE / name, f"/k2/{name}", ignore=["**/._*", "**/__pycache__"])

FLY = """
cd /k2
elodin run main.py > /tmp/log 2>&1
grep -a 'packets missed' /tmp/log >&2 || tail -c 3000 /tmp/log >&2
grep -a 'wall time' /tmp/log >&2
elodin-db export --format parquet --flatten --output /tmp/out /tmp/run > /tmp/export 2>&1 ||
    tail -c 1000 /tmp/export >&2
python score.py /tmp/out --json
echo "whole job $SECONDS s" >&2
"""

POLICIES = ("predictive", "fixed")
JOBS = {  # seconds before Modal stops a run, then the settings of each run
    "pilot": (600, [{"K2_HOURS": "0.5"}]),
    "main": (2400, [*({"K2_POLICY": x} for x in POLICIES), {"K2_TICKS": "2"}]),
    "final": (  # FINAL_TEST.md
        2200,
        [
            {
                "K2_CAMPAIGN": str(c),
                "K2_HOURS": hours,
                "K2_SEED": seed,
                "K2_POLICY": x,
                "K2_TICKS": "2",
            }
            for c, hours, seed in ((18, "96", "18"), (5, "48", "1"))
            for x in POLICIES
        ],
    ),
    "sweep": (
        1500,
        [
            {"K2_DRAW": str(n), "K2_SEED": str(n), "K2_POLICY": x, "K2_TICKS": "2"}
            for n in range(1, 21)
            for x in POLICIES
        ],
    ),
}


def fly(app, settings, limit):
    start = time.time()
    box = modal.Sandbox.create(
        "bash",
        "-c",
        FLY,
        app=app,
        image=image,
        runtime="vm",
        cpu=(1.0, 1.0),
        memory=(2048, 2048),
        timeout=limit,
        env=settings | {"ELODIN_DB_PATH": "/tmp/run", "ELODIN_NON_INTERACTIVE": "1"},
    )
    try:
        out, notes = box.stdout.read(), box.stderr.read()
    finally:
        box.terminate()
    result = {"settings": settings, "seconds": time.time() - start, "notes": notes}
    try:
        return result | json.loads(out)
    except json.JSONDecodeError:
        return result | {"failed": out[-1000:]}


def attempt(app, settings, limit):
    try:
        return fly(app, settings, limit)
    except modal.exception.Error as e:
        return {"settings": settings, "failed": repr(e)}


def main(job, out):
    limit, runs = JOBS[job]
    app = modal.App("kepler-k2")
    results = []
    with app.run(), ThreadPoolExecutor(len(runs)) as pool:
        for r in pool.map(lambda x: attempt(app, x, limit), runs):
            results.append(r)
            Path(out).write_text(json.dumps(results, indent=1))
    print(f"{len(results)} runs, {sum('failed' in r for r in results)} failed")


if __name__ == "__main__":
    main(*sys.argv[1:])
