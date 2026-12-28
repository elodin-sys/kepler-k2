"""Readers for the files that fetch.py downloads.

Times stay in MJD UTC, the clock the spacecraft telemetry uses. Light curve
times are barycentric and get converted here, never joined directly.
"""

import tarfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data"
ARCSEC = np.degrees(1) * 3600
WINDOW = {5: (57160.0, 57164.0), 18: (58270.0, 58274.0)}
MJD_UNIX = 40587.0
FGS_MODULES = ("01", "05", "21", "25")
FGS_MAX_GAP = 0.7  # seconds, primer's rule for splitting the guide star record

_KEYS = [("mjd", ">f8"), ("utc", "S23"), ("lc", ">f8"), ("sc", ">f8")]


def read_rows(file, columns, window=None):
    dtype = np.dtype(_KEYS + [(c, ">f8") for c in columns])
    rows = np.frombuffer((DATA / f"{file}.bin").read_bytes(), dtype)
    if window:
        rows = rows[(rows["mjd"] >= window[0]) & (rows["mjd"] < window[1])]
    return rows


def _read(name, columns, campaign, trim):
    return read_rows(f"c{campaign}_{name}", columns, WINDOW[campaign] if trim else None)


def pointing_error(campaign, axis, trim=True):
    """Fine pointing error about one axis in radians, about every 4 s."""
    return _read(f"ADATTERR{axis}", ["err"], campaign, trim)


def pointing_stats(campaign, trim=True):
    """Means and standard deviations over about 40 s, radians."""
    return _read("AttitudeErrors", ["mx", "my", "mz", "dx", "dy", "dz"], campaign, trim)


def wheel_speeds(campaign, trim=True):
    """Signed wheel speeds in rpm."""
    return _read("ReactionWheelSpeeds", ["rw1", "rw2", "rw3", "rw4"], campaign, trim)


def header_value(name, key):
    """One card from a saved FITS header."""
    text = (DATA / name).read_bytes().decode("ascii", "replace")
    for i in range(0, len(text), 80):
        card = text[i : i + 80]
        if card[:8].strip() == key:
            return card[10:].split("/")[0].strip().strip("'").strip()
    raise KeyError(key)


def _module_centroids(tar, campaign, module):
    out = {}
    f = tar.extractfile(f"ktwo-flc-c{campaign:02d}-{module}.txt")
    for line in f:
        if line.startswith(b"#"):
            continue
        cells = line.split(b",", 4)
        if len(cells) > 3 and cells[2].strip() and cells[3].strip():
            out[cells[0]] = (float(cells[2]), float(cells[3]))
    return out


def guide_star_burst(campaign):
    """Longest unbroken run with centroids from all four guide modules.

    Returns times (unix s), centroids shaped (n, 4, 2) as column then row, and
    the number of times all four modules share over the whole file.
    """
    with tarfile.open(DATA / f"ktwo-flc-c{campaign:02d}-xx.txt.tar.gz") as tar:
        modules = [_module_centroids(tar, campaign, m) for m in FGS_MODULES]
    shared = set(modules[0]).intersection(*modules[1:])

    def seconds(stamp):
        t = datetime.strptime(stamp.decode(), "%m/%d/%y %H:%M:%S.%f")
        return t.replace(tzinfo=UTC).timestamp()

    stamps = sorted(shared, key=seconds)
    t = np.array([seconds(s) for s in stamps])
    edges = np.concatenate([[0], np.flatnonzero(np.diff(t) > FGS_MAX_GAP) + 1, [len(t)]])
    longest = np.argmax(np.diff(edges))
    keep = slice(edges[longest], edges[longest + 1])
    xy = np.array([[m[s] for m in modules] for s in stamps[keep]])
    return t[keep], xy, len(stamps)
