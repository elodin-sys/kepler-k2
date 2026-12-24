"""Download the K2 flight records used by this project into data/.

The engineering bundles cover the whole mission (1.7 GB for one axis), so only
the rows around each four day window are requested. Byte ranges, sizes and
hashes come from the primer in elodin issue #1080.
"""

import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parent.parent / "data"
MAST = "https://archive.stsci.edu"
ENG = f"{MAST}/missions/k2/anc-eng/parameter-bundled/ktwo_anc-eng_"

# campaign: first byte, last byte
ERROR_4S = {5: (464323350, 469102849), 18: (1664704125, 1669483624)}
ERROR_40S = {5: (78641820, 79468319), 18: (278457505, 279284004)}
WHEELS = {5: (15012758, 15139157), 18: (42809382, 42935781)}

ROLL_STARS = ("211414081", "211554132", "211761571", "212013868", "212032829")

SHA256 = {
    "c5_ADATTERRX.bin": "e45b71804d5789bb91a5aa20df4a4db731aa58e0b752426b04c0ee5a615c7ddf",
    "c18_ADATTERRX.bin": "178cacd03e99312f80109ba5dc34068d98400001d8cbb22c24ebe63893ba871d",
    "ktwo-flc-c05-xx.txt.tar.gz": "367757a6b09bec63bc91525d96ab5db134e781c7bd7a14fe8bb6e6278548a681",
    "ktwo-flc-c18-xx.txt.tar.gz": "f3d787237c28b898196e682657851004e0b1518c151420dba7fcef51da675157",
}


def manifest():
    files = []
    for param in ("ADATTERRX", "ADATTERRY", "ADATTERRZ", "AttitudeErrors", "ReactionWheelSpeeds"):
        url = f"{ENG}{param}.fits"
        files.append((f"header_{param}.fits", url, (0, 5759)))
        ranges = {"AttitudeErrors": ERROR_40S, "ReactionWheelSpeeds": WHEELS}.get(param, ERROR_4S)
        for c, span in ranges.items():
            files.append((f"c{c}_{param}.bin", url, span))
    for c in (5, 18):
        for epic in ROLL_STARS:
            name = f"ktwo{epic}-c{c:02d}_llc.fits"
            url = f"{MAST}/pub/k2/lightcurves/c{c}/{epic[:4]}00000/{epic[4:6]}000/{name}"
            files.append((name, url, None))
        name = f"ktwo-flc-c{c:02d}-xx.txt.tar.gz"
        files.append((name, f"{MAST}/missions/k2/fgs/flc/{name}", None))
    files += [
        ("ktwo-anc-fgs.txt", f"{MAST}/missions/k2/fgs/flc/ktwo-anc-2019060091800.txt", None),
        (
            "c5_resat_anc-eng.fits.gz",
            f"{MAST}/missions/k2/anc-eng/lcs-anc-eng/2015/ktwo2015138151130_anc-eng.fits.gz",
            None,
        ),
        (
            "c5_resat_header.fits",
            f"{MAST}/missions/k2/raw_cadence_data/c5/2015138/kplr2015138151130_lcs-targ.fits",
            (0, 17279),
        ),
        (
            "c18_resat_header.fits",
            f"{MAST}/missions/k2/raw_cadence_data/c18/2018152/kplr2018152143316_lcs-targ.fits",
            (0, 17279),
        ),
    ]
    return files


def download(name, url, span):
    path = DATA / name
    if not path.exists():
        req = Request(url)
        if span:
            req.add_header("Range", f"bytes={span[0]}-{span[1]}")
        with urlopen(req, timeout=120) as r:
            if span:
                got = r.headers.get("Content-Range", "")
                if r.status != 206 or not got.startswith(f"bytes {span[0]}-{span[1]}/"):
                    raise RuntimeError(f"{name}: server ignored the byte range")
            body = r.read()
        if span and len(body) != span[1] - span[0] + 1:
            raise RuntimeError(f"{name}: short read, {len(body)} bytes")
        path.write_bytes(body)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if name in SHA256 and digest != SHA256[name]:
        raise RuntimeError(f"{name}: hash does not match the primer")
    note = "primer hash ok" if name in SHA256 else digest[:16]
    return f"{path.stat().st_size:>10}  {note}  {name}"


def main():
    DATA.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(download, *f) for f in manifest()]
    failed = 0
    for job in jobs:
        try:
            print(job.result())
        except (OSError, RuntimeError) as e:
            failed += 1
            print("FAILED", e)
    sys.exit(failed > 0)


if __name__ == "__main__":
    main()
