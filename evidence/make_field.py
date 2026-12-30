"""Write field.json, the stars that the focal plane view shows, from the Tycho-2 catalogue.

Each star is a direction in the commanded axes of its campaign, moved from the year 2000 to
the first day of that campaign, and its VT magnitude. One star without a mean position is
left out, and so are the guide stars, which come from stars.json.

    python -m evidence.make_field
"""

import json
from pathlib import Path

import numpy as np

from campaigns import CAMPAIGNS
from evidence.make_stars import body_axes
from evidence.records import DATA
from evidence.roll_from_stars import sky_basis
from focal_plane import FIELD

FAINTEST = 8.5  # VT
J2000 = 51544.5  # MJD
MAS = np.radians(1 / 3.6e6)
SAME_STAR = 30 / 206265  # further than any of these moves in 18 years


def catalogue():
    """RA, Dec, their proper motions (degrees, mas a year), BT and VT."""
    rows = []
    for line in (DATA / "tycho2.tsv").read_text().splitlines():
        cells = line.split("\t")
        if len(cells) == 9 and cells[0].strip().isdigit() and cells[3].strip():
            rows.append([float(c) for c in cells[3:]])
    return np.array(rows)


def field(campaign, guides, faintest=FAINTEST):
    years = (CAMPAIGNS[campaign].mjd - J2000) / 365.25
    out = []
    for ra, dec, east_rate, north_rate, _, magnitude in catalogue():
        star, east, north = sky_basis(ra, dec)
        star = star + years * MAS * (east_rate * east + north_rate * north)
        star = body_axes(campaign) @ (star / np.linalg.norm(star))
        inside = star[0] > np.cos(np.radians(FIELD / 2))
        new = np.linalg.norm(guides - star, axis=1).min() > SAME_STAR
        if inside and new and magnitude < faintest:
            out.append([*star.round(9).tolist(), magnitude])
    return sorted(out, key=lambda s: s[3])


if __name__ == "__main__":
    book = json.loads(Path("stars.json").read_text())
    fields = {str(c): field(c, np.array(book[str(c)]["guides"])) for c in CAMPAIGNS}
    text = ",\n".join(
        f' "{c}": [\n' + ",\n".join(f"  {json.dumps(s)}" for s in stars) + "\n ]"
        for c, stars in fields.items()
    )
    Path("field.json").write_text("{\n" + text + "\n}\n")
