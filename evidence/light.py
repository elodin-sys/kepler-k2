"""Does roll explain the brightness changes K2 recorded?

Feeds the recorded pointing error through the light model and compares it with
the recorded brightness of the same star. The spot width is fitted on the edge
star in campaign 5 only.

    python -m evidence.light 5
"""

import sys

import numpy as np
from astropy.io import fits

from evidence.make_stars import SCIENCE
from evidence.records import ARCSEC, DATA, WINDOW, pointing_error
from starlight import ScienceStar


def recorded(campaign, epic):
    with fits.open(DATA / f"ktwo{epic}-c{campaign:02d}_llc.fits") as f:
        t = f[1].data
        mjd = t["TIME"] - t["TIMECORR"] + 54832.5
        start, end = WINDOW[campaign]
        use = (t["SAP_QUALITY"] == 0) & (mjd >= start) & (mjd < end) & np.isfinite(t["SAP_FLUX"])
        return t["CADENCENO"][use], t["SAP_FLUX"][use].astype(float)


def mean_error(campaign, cadences):
    axes = [pointing_error(campaign, a, trim=False) for a in "XYZ"]
    # reported error has the opposite sign to the attitude
    return (
        np.array([[-np.nanmean(a["err"][a["lc"] == n]) for a in axes] for n in cadences]) * ARCSEC
    )


def flatten(light):
    """Take out slow change, which is mostly the star and not the pointing."""
    x = np.linspace(-1, 1, len(light))
    light = light / np.median(light)
    return light - np.polyval(np.polyfit(x, light, 3), x)


def compare(campaign, name, width=None):
    cadences, flux = recorded(campaign, SCIENCE[name])
    star = ScienceStar(campaign, name, **({"width": width} if width else {}))
    error = mean_error(campaign, cadences)
    model = star.light(error - np.median(error, axis=0))
    return flatten(flux) * 1e6, flatten(model) * 1e6


if __name__ == "__main__":
    c = int(sys.argv[1])
    if c == 5:
        widths = np.arange(0.4, 1.0, 0.01)
        miss = [np.std(np.subtract(*compare(5, "edge", w))) for w in widths]
        print(f"best spot width {widths[np.argmin(miss)]:.2f} pixels")
    for name in SCIENCE:
        flight, model = compare(c, name)
        print(
            f"C{c} {name:6s} flight {flight.std():6.0f} ppm  model {model.std():6.0f} ppm"
            f"  correlation {np.corrcoef(flight, model)[0, 1]:.2f}"
            f"  left over {np.std(flight - model):6.0f} ppm"
        )
