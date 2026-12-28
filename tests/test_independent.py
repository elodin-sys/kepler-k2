"""The flight program must fly the same with and without the recorded data on disk."""

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import polars as pl
import pytest

HERE = Path(__file__).resolve().parent.parent
HOURS = os.environ.get("K2_TEST_HOURS", "0.3")
RECORDED = "c5_ADATTERRX.bin"

pytestmark = pytest.mark.skipif(
    not (HERE / "data" / RECORDED).exists() or not shutil.which("elodin"),
    reason="needs elodin and evidence/fetch.py",
)


def fly(folder, with_data):
    """A short flight in a copy of the project, with or without its data folder."""
    skip = shutil.ignore_patterns("data", "dbs", ".git", "images", "__pycache__", "._*")
    shutil.copytree(HERE, folder / "k2", ignore=skip)
    if with_data:
        (folder / "k2" / "data").symlink_to(HERE / "data")
    env = os.environ | {
        "K2_HOURS": HOURS,
        "K2_TICKS": "2",
        "K2_CAMPAIGN": "5",
        "ELODIN_DB_PATH": str(folder / "db"),
        "ELODIN_NON_INTERACTIVE": "1",
    }
    run = subprocess.run(
        ["elodin", "run", "main.py"],
        cwd=folder / "k2",
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert "packets missed: 0 " in run.stdout + run.stderr, (run.stdout + run.stderr)[-2000:]
    export = ["elodin-db", "export", "--format", "parquet", "--flatten"]
    subprocess.run(
        [*export, "--output", str(folder / "out"), str(folder / "db")],
        check=True,
        capture_output=True,
    )
    return folder / "out"


def test_commands_do_not_depend_on_the_record(tmp_path):
    out = {}
    for name in ("with", "without"):
        (tmp_path / name).mkdir()
        out[name] = fly(tmp_path / name, name == "with")
    # make sure that the two runs really differ in what was on disk
    assert (out["with"] / "flight.roll.parquet").exists()
    assert not (out["without"] / "flight.roll.parquet").exists()
    for signal in ("wheel_cmd", "jet_cmd", "fsw", "pointing_error"):
        a, b = (
            pl.read_parquet(out[k] / f"kepler.{signal}.parquet").to_numpy()
            for k in ("with", "without")
        )
        assert len(a) > 10, signal
        assert np.array_equal(a, b), signal
