"""The layout with the marker overlays and, for Elodin 0.23.0, without them."""

import numpy as np
import pytest

import schematic
from focal_plane import EDGE, MIDDLE, TOLERANCE
from schematic import TRAIL, flight_layout


def test_layout_without_overlays_still_has_every_camera(monkeypatch):
    monkeypatch.setattr(schematic, "OVERLAYS", False)
    text = flight_layout(True).emit_kdl()
    for view in ("field", "middle", "edge"):
        assert f"video_stream kepler.{view} " in text
    assert "overlay_" not in text
    assert "telemetry_panel" not in text


@pytest.mark.skipif(not schematic.OVERLAYS, reason="Elodin 0.23.0 has no overlays")
def test_layout_with_overlays():
    text = flight_layout(True).emit_kdl()
    assert text.count("overlay_ellipse") == 2
    # the middle and four guide stars, the trail, then a cross and two rings for each zoomed picture
    assert text.count("overlay_marker") == 5 + TRAIL + 6
    assert text.count("telemetry_panel") == 1
    # the red rings, shown only outside the circle, for the boresight and the guide star
    for number in (1, 2):
        assert text.count(f"kepler.offset[{number}] - {TOLERANCE}") == 1


@pytest.mark.skipif(not schematic.OVERLAYS, reason="Elodin 0.23.0 has no overlays")
def test_circle_is_as_large_as_the_tolerance():
    """The editor draws radius sqrt(-2 ln(1 - c) * variance) for confidence c."""
    for view in (MIDDLE, EDGE):
        kdl = schematic.ui.schematic(
            schematic.camera(view, "x", lambda v=view: schematic.target(v, "x", 1))
        ).emit_kdl()
        line = next(text for text in kdl.splitlines() if "overlay_ellipse" in text)
        variance = float(line.split("covariance=")[1].split("(")[1].split(",")[0])
        radius = np.sqrt(-2 * np.log(0.3) * variance) / view.zoom
        assert radius == pytest.approx(TOLERANCE, abs=1e-4)
