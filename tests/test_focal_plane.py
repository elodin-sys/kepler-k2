"""The projection against numbers worked out by hand from 3.98 arcsec per pixel."""

import numpy as np
import pytest

import optics
import params as p
from focal_plane import (
    BORESIGHT,
    EDGE,
    FIELD,
    FOCAL_LENGTH,
    GUIDE,
    MIDDLE,
    PIXEL_SIZE,
    STARS,
    WHOLE,
    edge_shift,
    project,
    pushed,
)
from score import edge_motion

STILL = np.array([0.0, 0.0, 0.0, 1.0])


def turned(axis, arcsec):
    half = arcsec / p.ARCSEC / 2
    q = np.zeros(4)
    q[axis], q[3] = np.sin(half), np.cos(half)
    return q


def test_focal_length_and_pixel_size_give_the_published_plate_scale():
    assert PIXEL_SIZE / FOCAL_LENGTH * p.ARCSEC == pytest.approx(p.PIXEL, abs=0.001)


def test_boresight_star_lands_in_the_middle():
    assert project(BORESIGHT, STILL) == pytest.approx([0, 0], abs=1e-12)


@pytest.mark.parametrize(
    ("axis", "pixel"),
    [
        (2, (2.5126, 0.0)),  # the telescope turns to +Y, the star is left behind towards -Y
        (1, (0.0, -2.5126)),  # the telescope dips to -Z, the star is left behind towards +Z
    ],
)
def test_ten_arcsec_moves_the_middle_star_ten_over_3_98_pixels(axis, pixel):
    assert project(BORESIGHT, turned(axis, 10.0)) == pytest.approx(pixel, abs=1e-3)


def test_roll_turns_the_edge_and_leaves_the_middle():
    roll = turned(0, 100.0)
    assert project(BORESIGHT, roll) == pytest.approx([0, 0], abs=1e-12)

    # 6.7 degrees towards +Y: tan(6.7 deg) * 1399.2 / 0.027 = 6087.7 pixels from the middle.
    # 100 arcsec is 4.848e-4 rad, so the star moves 2.951 pixels, square to that direction.
    a = np.radians(6.7)
    star = np.array([np.cos(a), np.sin(a), 0.0])
    assert project(star, STILL) == pytest.approx([-6087.7, 0.0], abs=0.1)
    assert project(star, roll) - project(star, STILL) == pytest.approx([0, 2.951], abs=2e-3)


def test_roll_is_a_rotation_of_the_whole_field():
    rng = np.random.default_rng(3)
    stars = np.c_[np.ones(50), rng.uniform(-0.13, 0.13, (50, 2))]
    stars /= np.linalg.norm(stars, axis=1, keepdims=True)
    before, after = project(stars, STILL), project(stars, turned(0, 3600.0))
    angle = np.arctan2(after[:, 1], after[:, 0]) - np.arctan2(before[:, 1], before[:, 0])
    assert np.degrees((angle + np.pi) % (2 * np.pi) - np.pi) == pytest.approx(-1.0, abs=1e-9)
    assert np.hypot(*after.T) == pytest.approx(np.hypot(*before.T))


def test_agrees_with_the_guide_camera():
    """optics.py works on a plane at each star, so away from the middle the scale differs by
    up to 1 / cos^2, which is 1.4 percent at 6.7 degrees."""
    q = np.array([20.0, -3.0, 5.0, 0.0]) / p.ARCSEC / 2
    q[3] = np.sqrt(1 - q @ q)
    here = np.hypot(*(project(optics.STARS, q) - project(optics.STARS, STILL)).T) * p.PIXEL
    guide = np.hypot(*optics.centroids(q)) * p.GUIDE_PIXEL
    assert here == pytest.approx(guide, rel=0.015)


def test_edge_shift_is_the_one_that_flights_are_scored_with():
    error = np.array([-12.0, 0.3, 0.4])
    assert edge_shift(error) == pytest.approx(edge_motion(error[None])[0])


def test_each_view_has_its_target_in_the_middle_of_the_picture():
    for view in (WHOLE, MIDDLE, EDGE):
        assert view.axes[:, 0] == pytest.approx(view.target)
        assert view.image(view.target, STILL) == pytest.approx([300, 300], abs=1e-6)


def test_whole_field_fits_in_its_picture():
    assert WHOLE.fov == pytest.approx(FIELD)
    pixels = WHOLE.image(STARS, STILL)
    assert pixels.min() > 0
    assert pixels.max() < WHOLE.side


def test_zoomed_view_shows_roll_at_the_real_scale():
    """3.2 pixels are 600 image pixels. The guide star is 6.72 degrees out, so 10 arcsec of
    roll moves it 10 / 3.98 * sin(6.72 deg) = 0.294 pixels, or 55.1 image pixels."""
    moved = EDGE.image(GUIDE, turned(0, 10.0)) - EDGE.image(GUIDE, STILL)
    assert np.hypot(*moved) == pytest.approx(55.1, abs=0.1)


def test_boresight_error_in_pixels_for_a_known_attitude_error():
    """3 arcsec about Y and 4 about Z are 5 arcsec together, 5 / 3.98 = 1.256 pixels."""
    q = np.array([0.0, 3.0, 4.0, 0.0]) / p.ARCSEC / 2
    q[3] = np.sqrt(1 - q @ q)
    place = MIDDLE.image(BORESIGHT, q)
    assert MIDDLE.distance(place) == pytest.approx(1.256, abs=1e-3)
    # Z moves it to the right, Y up, 100 image pixels for each science pixel
    assert place == pytest.approx([300 + 100.5, 300 - 75.4], abs=0.1)


def test_trail_keeps_the_last_places_newest_first():
    trail = np.full(6, np.nan)
    for hour in range(1, 6):
        trail = pushed(trail, np.array([hour, -hour]))
        known = trail[np.isfinite(trail)].reshape(-1, 2)[:, 0]
        assert known.tolist() == list(range(hour, 0, -1))[:3]
    assert trail.tolist() == [5, -5, 4, -4, 3, -3]
