"""The star list of the focal plane view."""

import json
from pathlib import Path

import numpy as np
import pytest

import params as p
from evidence.records import DATA
from focal_plane import FIELD

FIELDS = json.loads((Path(__file__).parent.parent / "field.json").read_text())
AREA = 2 * np.pi * (1 - np.cos(np.radians(FIELD / 2))) * np.degrees(1) ** 2
needs_catalogue = pytest.mark.skipif(
    not (DATA / "tycho2.tsv").exists(), reason="run evidence/fetch.py first"
)


@pytest.mark.parametrize("campaign", ["5", "18"])
def test_as_many_bright_stars_as_the_sky_has_on_average(campaign):
    """About 16000 stars are brighter than magnitude 7, one per 2.6 square degrees (van der
    Kruit, arXiv 2208.13496). A field of 80 stars scatters by 9, and the density also
    changes with the distance from the Milky Way."""
    bright = sum(s[3] < 7 for s in FIELDS[campaign])
    assert bright == pytest.approx(AREA / 2.6, rel=0.35)


@pytest.mark.parametrize("campaign", ["5", "18"])
def test_stars_are_unit_vectors_inside_the_field(campaign):
    stars = np.array(FIELDS[campaign])[:, :3]
    assert np.linalg.norm(stars, axis=1) == pytest.approx(1, abs=1e-8)
    assert np.degrees(np.arccos(stars[:, 0])).max() <= FIELD / 2


@needs_catalogue
def test_catalogue_has_the_first_guide_star_where_the_guide_camera_expects_it():
    from evidence.make_field import field

    book = json.loads((DATA.parent / "stars.json").read_text())
    guide = np.array(book["5"]["guides"][0])
    nowhere = np.array([[-1.0, 0.0, 0.0]])
    stars = np.array(field(5, nowhere, faintest=9.0))[:, :3]
    assert np.linalg.norm(stars - guide, axis=1).min() * p.ARCSEC < 0.5


@needs_catalogue
def test_file_is_what_the_catalogue_gives():
    from evidence.make_field import field

    book = json.loads((DATA.parent / "stars.json").read_text())
    for c, stars in FIELDS.items():
        assert np.array(field(int(c), np.array(book[c]["guides"]))) == pytest.approx(
            np.array(stars), abs=2e-9
        )
