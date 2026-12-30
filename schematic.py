"""Editor layouts.

The editor draws one axis label past each end of a graph. It is cut in half when it lands
on the border, which always happens if the range is the same up and down or starts above
zero. The ranges here are uneven on purpose.
"""

import numpy as np
from elodin import ui

import optics
import params as p
from focal_plane import EDGE, GUIDE, MAGNITUDES, MIDDLE, STARS, TOLERANCE, WHOLE
from model import kepler

FLIGHT = ui.color(235, 235, 235)
MODEL = ui.color(255, 150, 40)
SUN = ui.color(255, 210, 60)
WHEEL = ui.color(90, 200, 255)
WEAK = ui.color(255, 80, 160)
XYZ = [ui.color(255, 100, 90), ui.color(110, 220, 110), ui.color(100, 150, 255)]
# roll one way and the other, then the pair for the wheels both ways
JETS = [MODEL, WEAK, WHEEL, FLIGHT]
# the same colour for x and y of one guide star
STARS_COLORS = [
    ui.color(*c) for c in ((255, 150, 40), (90, 200, 255), (150, 230, 120), (220, 130, 255))
]

# Distances to the stars. They only have to be far beyond the spacecraft, which stands at the
# origin with the cameras. The zoomed picture needs a much smaller star, so its own one is
# behind the others, and each camera only sees what is further away than its STARTS.
FIELD_STARS, ZOOM_STAR = 1e4, 1e5
STARTS = {WHOLE.name: 0.5 * FIELD_STARS, MIDDLE.name: 0.5 * ZOOM_STAR, EDGE.name: 0.5 * ZOOM_STAR}


# Markers over camera pictures and the table of numbers came after Elodin 0.23.0
OVERLAYS = hasattr(ui, "overlay_marker")
TRAIL = 6  # places of the guide star to show, one an hour
GOOD, BAD = ui.color(110, 220, 110), ui.color(255, 60, 60)
DOTS = ui.color(40, 110, 255)  # seen on the white star and on black


def replay_layout():
    def pair(signal, name, low, high):
        return ui.graph(
            f"flight.{signal}, kepler.{signal}",
            name=name,
            auto_y_range=False,
            y_min=low,
            y_max=high,
            colors=[FLIGHT, MODEL],
        )

    return ui.schematic(
        ui.vsplit(
            pair("roll", "Roll, arcsec (white flight, orange model)", -40.0, 30.0),
            pair("wheel_rpm[0]", "Wheel 1, rpm", 0.0, 5500.0),
            pair("wheel_rpm[1]", "Wheel 3, rpm", -5500.0, 0.0),
        ),
    )


def arrow(vector, name, color, length, turns=True):
    return ui.vector_arrow(
        vector,
        origin="show.pose",
        name=name,
        color=color,
        scale=length,
        normalize=True,
        body_frame=turns,
        thickness=0.15,
    )


def arrows():
    """The Sun stays put while the magnified spacecraft turns, the rest turn with it."""
    x, y, z = p.WHEEL_AXIS
    return [
        arrow("kepler.sun_direction", "Sun", SUN, 4.0, turns=False),
        arrow(f"({x}, {y}, {z})", "Wheel 1", WHEEL, 2.6),
        arrow(f"({x}, {y}, {-z})", "Wheel 3", WHEEL, 2.6),
        arrow(f"(1.0, {-p.TILT:.4f}, 0.0)", "Wheels cannot push", WEAK, 3.2),
    ]


def star(direction, distance, radius):
    """A ball with this angular radius, in radians."""
    x, y, z = np.asarray(direction) * distance
    mesh = ui.sphere(distance * np.tan(radius), color=ui.color(255, 250, 235), emissivity=1.0)
    return ui.object_3d(f"(0, 0, 0, 1, {x:.6f}, {y:.6f}, {z:.6f})", mesh=mesh)


def sky():
    """Brighter stars are drawn larger. For the zoomed picture there is one guide star, as
    wide as the blur of the telescope at half its height."""
    field = np.vstack([STARS, optics.STARS])
    size = np.interp(np.append(MAGNITUDES, p.GUIDE_KP), [4.0, 8.5], [0.14, 0.03])
    blur = 1.1775 * p.SPOT_WIDTH * p.PIXEL / p.ARCSEC
    shown = [star(s, FIELD_STARS, r) for s, r in zip(field, np.radians(size), strict=True)]
    return [*shown, star(GUIDE, ZOOM_STAR, blur)]


def titled(name, view):
    return f"{name}, " + (
        f"circle {TOLERANCE} pixels" if OVERLAYS else f"{view.across} pixels wide"
    )


def camera(view, name, marks, **more):
    if OVERLAYS:
        more |= {"width": view.side, "height": view.side, "overlays": marks()}
    return ui.video_stream(f"kepler.{view.name}", name=name, **more)


def target(view, place, number):
    """A cross where the star belongs, a circle for the tolerance and a ring where the star
    is. The ring turns red outside the circle."""
    middle = f"({view.side / 2}, {view.side / 2})"
    # the editor draws an ellipse for 70 percent of a normal distribution
    spread = (TOLERANCE * view.zoom) ** 2 / (-2 * np.log(1 - 0.7))
    return [
        ui.overlay_ellipse(middle, f"({spread:.3f}, 0.0, {spread:.3f})", color=GOOD),
        ui.overlay_marker(middle, shape="plus", radius=14.0, color=WEAK),
        ui.overlay_marker(
            f"kepler.{place}",
            radius=9.0,
            line_width=2.5,
            color=MODEL,
        ),
        ui.overlay_marker(
            f"kepler.{place}",
            active=f"kepler.offset[{number}] - {TOLERANCE}",  # drawn while this is above zero
            radius=9.0,
            line_width=2.5,
            color=BAD,
        ),
    ]


def trail():
    return [
        ui.overlay_marker(
            f"(kepler.guide_trail[{2 * i}], kepler.guide_trail[{2 * i + 1}])",
            shape="circle",
            radius=5.5,
            color=DOTS,
        )
        for i in range(TRAIL)
    ]


def field_marks():
    """Boxes where the four guide stars belong and a cross in the middle of the field."""
    places = WHOLE.image(optics.STARS, np.array([0.0, 0.0, 0.0, 1.0]))
    boxes = [
        ui.overlay_marker(f"({u:.2f}, {v:.2f})", shape="box", radius=9.0, color=MODEL, label=name)
        for (u, v), name in zip(places, ("guide 1", "guide 5", "guide 21", "guide 25"), strict=True)
    ]
    middle = f"({WHOLE.side / 2}, {WHOLE.side / 2})"
    return [ui.overlay_marker(middle, shape="plus", radius=10.0, color=FLIGHT), *boxes]


def numbers():
    def row(label, signal, unit, precision=2, **more):
        return ui.telemetry_field(label, f"kepler.{signal}", unit=unit, precision=precision, **more)

    return ui.telemetry_panel(
        ui.telemetry_section(
            "POINTING ERROR",
            row("Boresight", "offset[0]", "arcsec", 3),
            row("Boresight", "offset[1]", "px", 3),
            row("Roll", "pointing_error[0]", "arcsec", signed=True),
            row("Roll", "pointing_error[0]", "deg", 5, scale=1 / 3600, signed=True),
        ),
        ui.telemetry_section(
            "STAR SHIFT",
            row("Guide star 1", "offset[2]", "px", 3),
            row("8 deg out", "offset[3]", "px", 3),
        ),
        ui.telemetry_section("THRUSTERS", row("Last firing", "since_firing", "h ago")),
        name="Pointing",
        share=0.3,
    )


def flight_layout(with_record):
    def graph(signals, name, low, high, **more):
        return ui.graph(signals, name=name, auto_y_range=False, y_min=low, y_max=high, **more)

    roll, wheels = "kepler.pointing_error[0]", "kepler.wheel_rpm"
    title, colors = "Roll, arcsec", [MODEL]
    if with_record:
        roll, wheels = f"flight.roll, {roll}", f"flight.wheel_rpm, {wheels}"
        title, colors = "Roll, arcsec (white: Kepler)", [FLIGHT, MODEL]
    view = ui.viewport(
        name="Kepler, pointing error x1000",
        fov=32.0,
        pos="(0,0,0,1, 4,7,10)",
        look_at="(0,0,0,1, 1.0,0.4,0)",
        show_grid=False,
        show_view_cube=False,
        arrows=arrows(),  # inside the view, or their names cover the graphs too
        active=True,
    )
    wheel_colors = [c for c in colors for _ in range(2)]
    graphs = ui.tabs(
        graph(roll, title, -30.0, 20.0, colors=colors),
        graph(wheels, "Wheels, rpm", -5200.0, 6600.0, colors=wheel_colors),
        graph("kepler.sun_push[0]", "Sun on Z, 1e-6 N m", -55.0, 0.0, colors=[SUN]),
        graph("kepler.sun_push[1]", "Sun on roll, 1e-9 N m", -75.0, 0.0, colors=[WEAK]),
        graph("kepler.turn_rate", "Body rates, arcsec/s", -0.3, 0.6, colors=XYZ),
        graph("kepler.latest_pulse", "Latest thruster pulse, ms", 0.0, 110.0, colors=JETS),
        graph("kepler.fuel_used", "Hydrazine, g", 0.0, 25.0),
        graph("kepler.light_change", "Starlight, %", -6.0, 3.0),
        graph("kepler.fsw[0], kepler.fsw[5]", "Mode and stars", 0.0, 7.0),
        share=0.4,
    )
    guides = graph(
        "kepler.guide_offset",
        "Four guide stars, pixels",
        -0.8,
        1.7,
        colors=STARS_COLORS + STARS_COLORS,
        share=0.36,
    )
    return ui.schematic(
        ui.hsplit(
            ui.vsplit(view, graphs, share=0.5),
            ui.vsplit(
                ui.hsplit(
                    camera(WHOLE, "Kepler focal plane, whole field, 16 deg", field_marks),
                    camera(
                        EDGE,
                        titled("Guide star 1", EDGE),
                        lambda: trail() + target(EDGE, "guide_pixel", 2),
                    ),
                    share=0.58,
                ),
                ui.hsplit(
                    *([numbers()] if OVERLAYS else []),
                    camera(
                        MIDDLE,
                        titled("Boresight", MIDDLE),
                        lambda: target(MIDDLE, "middle_pixel", 1),
                        share=0.34,
                    ),
                    guides,
                    share=0.42,
                ),
                share=0.5,
            ),
        ),
        *kepler("show.pose"),
        *sky(),
        ui.window(title="Kepler K2", screen=0, rect=(0, 0, 100, 100)),
    )
