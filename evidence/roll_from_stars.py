"""Rebuild spacecraft roll from five science stars and compare it with the
roll error the spacecraft reported. Follows the experiment in the primer.
"""

import numpy as np
from astropy.io import fits

from evidence.fetch import ROLL_STARS
from evidence.records import ARCSEC, DATA, WINDOW, pointing_error

# K2 Handbook table 2: RA, Dec, roll in degrees
BORESIGHT = {
    5: (130.1576478, 16.8296140, 166.0591297),
    18: (130.1610170, 16.8278629, 165.8977388),
}


def sky_basis(ra, dec):
    r, d = np.radians([ra, dec])
    s = np.array([np.cos(d) * np.cos(r), np.cos(d) * np.sin(r), np.sin(d)])
    east = np.array([-np.sin(r), np.cos(r), 0.0])
    return s, east, np.cross(s, east)


def compare(campaign, columns=("MOM_CENTR1", "MOM_CENTR2")):
    rows, motion, good = [], [], []
    cadence = None
    for epic in ROLL_STARS:
        with fits.open(DATA / f"ktwo{epic}-c{campaign:02d}_llc.fits") as f:
            t, wcs = f[1].data, f[2].header
            if cadence is None:
                cadence = t["CADENCENO"].copy()
                mjd = t["TIME"] - t["TIMECORR"] + 54832.5
            assert np.array_equal(cadence, t["CADENCENO"])
            _, east, north = sky_basis(wcs["CRVAL1"], wcs["CRVAL2"])
            pc = [[wcs["PC1_1"], wcs["PC1_2"]], [wcs["PC2_1"], wcs["PC2_2"]]]
            to_sky = 3600 * np.diag([wcs["CDELT1"], wcs["CDELT2"]]) @ pc
            xy = np.array([t[columns[0]], t[columns[1]]], float)
            good.append((t["SAP_QUALITY"] == 0) & np.isfinite(xy).all(axis=0))
            rows += [-north, east]
            motion += list(to_sky @ (xy - np.nanmedian(xy, axis=1, keepdims=True)))
    start, end = WINDOW[campaign]
    use = np.all(good, axis=0) & (mjd >= start) & (mjd < end)
    theta = np.linalg.lstsq(np.array(rows), np.array(motion)[:, use], rcond=None)[0]
    roll = sky_basis(*BORESIGHT[campaign][:2])[0] @ theta

    # the bundle's own cadence numbers, untrimmed, as in the primer
    x = pointing_error(campaign, "X", trim=False)
    reported, seen, kept = [], [], []
    for lc, r in zip(cadence[use], roll):
        e = x["err"][x["lc"] == lc]
        if len(e) >= 430 and np.isfinite(e).all():
            reported.append(e.mean() * ARCSEC)
            seen.append(r)
            kept.append(lc)
    return np.array(kept), np.array(reported), np.array(seen)


if __name__ == "__main__":
    for c in (5, 18):
        for name in ("MOM_CENTR", "POS_CORR"):
            _, rep, seen = compare(c, (name + "1", name + "2"))
            print(
                f"C{c} {name:9} n={len(rep)} corr={np.corrcoef(rep, seen)[0, 1]:.6f}"
                f" slope={np.polyfit(rep, seen, 1)[0]:.6f} sd_sum={np.std(rep + seen):.6f}"
            )
