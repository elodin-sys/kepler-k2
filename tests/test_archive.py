"""Checks against the numbers printed in the primer (elodin issue #1080)."""

import numpy as np
import pytest

from evidence import records
from evidence.roll_from_stars import compare

pytestmark = pytest.mark.skipif(
    not (records.DATA / "c5_ADATTERRX.bin").exists(), reason="run evidence/fetch.py first"
)


@pytest.mark.parametrize(
    "campaign, rows, means, wheels, lowest, cadence",
    [(5, 86397, 8639, 1441, -3200.370, 108605), (18, 86407, 8644, 1454, -3094.479, 162926)],
)
def test_row_counts_and_extremes(campaign, rows, means, wheels, lowest, cadence):
    for axis in "XYZ":
        assert len(records.pointing_error(campaign, axis)) == rows
    assert len(records.pointing_stats(campaign)) == means
    speeds = records.wheel_speeds(campaign)
    assert len(speeds) == wheels
    assert not speeds["rw2"].any() and not speeds["rw4"].any()
    x = records.pointing_error(campaign, "X")
    i = np.argmin(x["err"])
    assert x["err"][i] * records.ARCSEC == pytest.approx(lowest, abs=1e-3)
    assert x["lc"][i] == cadence


def test_exposure_edges_differ_from_cadence_numbers():
    x = records.pointing_error(5, "X")
    start = float(records.header_value("c5_resat_header.fits", "STARTIME"))
    end = float(records.header_value("c5_resat_header.fits", "END_TIME"))
    assert np.sum((x["mjd"] >= start) & (x["mjd"] <= end)) == 441
    assert np.sum(x["lc"] == 108605) == 442


@pytest.mark.parametrize(
    "campaign, corr, slope, spread",
    [(5, -0.999967, -1.075119, 0.561051), (18, -0.999962, -1.024433, 0.213565)],
)
def test_roll_from_stars(campaign, corr, slope, spread):
    _, reported, seen = compare(campaign)
    assert len(seen) == 171
    assert np.corrcoef(reported, seen)[0, 1] == pytest.approx(corr, abs=1e-4)
    assert np.polyfit(reported, seen, 1)[0] == pytest.approx(slope, abs=1e-4)
    assert np.std(reported + seen) == pytest.approx(spread, abs=1e-4)


@pytest.mark.parametrize(
    "campaign, shared, first_star",
    [(5, 69819, (0.034760, 0.034824)), (18, 76058, (0.026760, 0.026125))],
)
def test_guide_star_burst(campaign, shared, first_star):
    t, xy, n = records.guide_star_burst(campaign)
    assert (n, len(t)) == (shared, 7200)
    assert xy[:, 0].std(axis=0, ddof=1) == pytest.approx(first_star, abs=1e-6)
