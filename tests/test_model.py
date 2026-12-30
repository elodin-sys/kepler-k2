"""The drawn spacecraft must be the one that the physics uses."""

import re

import numpy as np
import pytest

import params as p
import sunlight
import thrusters
from schematic import arrows, flight_layout, replay_layout, sky


def test_layout_has_every_surface_jet_and_arrow():
    text = flight_layout(True).emit_kdl()
    drawn = [s for s in sunlight.SURFACES if "panel" in s[0] or "sunshade" in s[0]]
    # six panels and shades, three boxes for the bus, one tube, eight jets, then the sky
    parts = len(drawn) + 3 + 1 + len(thrusters.JETS)
    assert text.count("object_3d") == parts + len(sky())
    for *_, place in drawn:
        x, y, z = np.array(place) - [sunlight.FITTED.along, 0, 0]
        assert f"translate({x:.3f}, {y:.3f}, {z:.3f})" in text
    assert text.count("vector_arrow") == len(arrows()) == 4


def test_arrow_the_wheels_cannot_push_is_square_to_both_wheels():
    weak = np.array([1.0, -p.TILT, 0.0])
    assert weak @ p.wheel_axes() == pytest.approx([0, 0], abs=1e-12)


def test_no_graph_range_makes_the_editor_cut_its_labels():
    for layout in (flight_layout(True), replay_layout()):
        text = layout.emit_kdl()
        low, high = (
            [float(v) for v in re.findall(rf"{k}=(-?[\d.]+)", text)] for k in ("y_min", "y_max")
        )
        assert len(low) == len(high) > 0
        assert all(a <= 0 <= b and a != -b for a, b in zip(low, high))
