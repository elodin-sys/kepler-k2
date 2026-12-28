"""The campaign 18 prediction must not see anything measured in campaign 18."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent

# Runs in its own process, notes every file that is opened and prints those from data/
WATCH = """
import sys
seen = []
sys.addaudithook(lambda event, args: seen.append(str(args[0])) if event == "open" else None)
{code}
print("OPENED", [f for f in seen if "/data/" in f.replace("\\\\", "/") or "horizons" in f])
"""


def opened(code):
    run = subprocess.run(
        [sys.executable, "-c", WATCH.format(code=code)],
        cwd=HERE,
        env=os.environ | {"K2_CAMPAIGN": "18"},
        capture_output=True,
        text=True,
        check=True,
    )
    return run.stdout.split("OPENED")[-1].strip()


def test_the_watcher_notices_a_flight_record():
    if not (HERE / "data" / "c5_ADATTERRX.bin").exists():
        pytest.skip("run evidence/fetch.py first")
    code = "from evidence.records import wheel_speeds; wheel_speeds(5)"
    assert "c5_ReactionWheelSpeeds" in opened(code)


def test_prediction_opens_no_flight_record():
    assert opened("import predict; predict.sunlight.sun_path(18, 58270.0, 0.0)") == "[]"


def test_simulation_of_campaign_18_opens_no_flight_record():
    assert opened("import main; assert main.flight_record() is None; main.outside_torque()") == "[]"


def test_campaign_18_carries_only_its_starting_point():
    from campaigns import CAMPAIGNS

    assert CAMPAIGNS[18].roll_torque is None
    assert set(vars(CAMPAIGNS[18])) == {"begin", "mjd", "wheels", "roll_torque"}


def test_prediction_code_never_mentions_the_measured_values():
    """None of the first round's campaign 18 torques may come back as numbers."""
    old = r"5\.161e-0?5|-75\.9|-59\.3|-65\.1|-63\.7|-72\.7|-73\.5|-69\.3|-67\.9|-59\.7|-78\.7"
    for name in ("predict.py", "sunlight.py", "campaigns.py", "main.py", "params.py", "sun.json"):
        text = (HERE / name).read_text()
        assert not re.search(old, text), name
        assert "fit_campaign" not in text, name
