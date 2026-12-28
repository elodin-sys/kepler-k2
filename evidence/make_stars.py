"""Write stars.json and sun.json, the geometry that main.py needs without any download.

Guide star directions, and for two science stars the pixels that were summed,
the star's place among them and how far it moves per arcsec of pointing error.

    python -m evidence.make_stars
"""

import json
from pathlib import Path

import numpy as np
from astropy.io import fits

from evidence.records import DATA, WINDOW
from evidence.roll_from_stars import BORESIGHT, sky_basis
from evidence.sun_record import sun_vectors

SCIENCE = {"centre": "211761571", "edge": "211414081"}


def body_axes(campaign):
    ra, dec, roll = BORESIGHT[campaign]
    x, east, north = sky_basis(ra, dec)
    y = east * np.cos(np.radians(roll)) + north * np.sin(np.radians(roll))
    return np.array([x, y, np.cross(x, y)])


def guide_stars(campaign):
    out = []
    for line in (DATA / "ktwo-anc-fgs.txt").read_text().splitlines():
        cells = line.split(",")
        if cells[0] == f"{campaign:02d}" and cells[2] == "01":
            out.append(body_axes(campaign) @ sky_basis(float(cells[4]), float(cells[5]))[0])
    return np.array(out)


def science_star(campaign, epic):
    with fits.open(DATA / f"ktwo{epic}-c{campaign:02d}_llc.fits") as f:
        t, wcs, mask = f[1].data, f[2].header, f[2].data
        star, east, north = sky_basis(f[0].header["RA_OBJ"], f[0].header["DEC_OBJ"])
        mjd = t["TIME"] - t["TIMECORR"] + 54832.5
        start, end = WINDOW[campaign]
        use = (t["SAP_QUALITY"] == 0) & (mjd >= start) & (mjd < end)
        place = [np.nanmean(t[c][use], dtype=float) for c in ("MOM_CENTR1", "MOM_CENTR2")]
        row, column = np.nonzero(mask & 2)
        pc = [[wcs["PC1_1"], wcs["PC1_2"]], [wcs["PC2_1"], wcs["PC2_2"]]]
        to_sky = 3600 * np.diag([wcs["CDELT1"], wcs["CDELT2"]]) @ pc
        pixels = np.stack([column + wcs["CRVAL1P"], row + wcs["CRVAL2P"]], axis=1)
    axes = body_axes(campaign)
    # turning the body about each axis moves the star by star x axis on the sky
    sky = np.array([np.cross(star, a) @ np.stack([east, north], axis=1) for a in axes]).T
    return {
        "epic": epic,
        "degrees": np.degrees(np.arccos(star @ axes[0])),
        "place": place,
        "pixels": pixels.tolist(),
        "shift": (np.linalg.inv(to_sky) @ sky).tolist(),
    }


if __name__ == "__main__":
    book = {
        str(c): {
            "guides": guide_stars(c).tolist(),
            "science": {k: science_star(c, epic) for k, epic in SCIENCE.items()},
        }
        for c in (5, 18)
    }
    Path("stars.json").write_text(json.dumps(book, indent=1) + "\n")

    book = {}
    for c in (5, 18):
        days, far, sun = sun_vectors(c)
        near = (days > WINDOW[c][0] - 2) & (days < WINDOW[c][1] + 4)
        path = {"mjd": days[near], "range_au": far[near], "sun": sun[near]}
        book[str(c)] = {k: v.round(9).tolist() for k, v in path.items()}
    Path("sun.json").write_text(json.dumps(book, indent=1) + "\n")
