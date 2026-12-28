"""Editor layouts.

The editor draws one axis label past each end of a graph. It is cut in half when it lands
on the border, which always happens if the range is the same up and down or starts above
zero. The ranges here are uneven on purpose.
"""

from elodin import ui

import params as p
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
STARS = [ui.color(*c) for c in ((255, 150, 40), (90, 200, 255), (150, 230, 120), (220, 130, 255))]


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
    return ui.schematic(
        ui.hsplit(
            ui.vsplit(
                view,
                ui.tabs(
                    graph(roll, title, -30.0, 20.0, colors=colors),
                    graph(wheels, "Wheels, rpm", -5200.0, 6600.0, colors=wheel_colors),
                    graph("kepler.fuel_used", "Hydrazine, g", 0.0, 25.0),
                    graph("kepler.light_change", "Starlight, %", -6.0, 3.0),
                    graph("kepler.fsw[0], kepler.fsw[5]", "Mode and stars", 0.0, 7.0),
                    share=0.4,
                ),
                share=0.5,
            ),
            ui.vsplit(
                ui.hsplit(
                    graph("kepler.sun_push[0]", "Sun on Z, 1e-6 N m", -55.0, 0.0, colors=[SUN]),
                    graph("kepler.sun_push[1]", "Sun on roll, 1e-9 N m", -75.0, 0.0, colors=[WEAK]),
                ),
                ui.hsplit(
                    graph("kepler.turn_rate", "Body rates, arcsec/s", -0.3, 0.6, colors=XYZ),
                    graph(
                        "kepler.latest_pulse", "Latest thruster pulse, ms", 0.0, 110.0, colors=JETS
                    ),
                ),
                graph(
                    "kepler.guide_offset",
                    "Four guide stars, offset in pixels",
                    -0.8,
                    1.7,
                    colors=STARS + STARS,
                ),
                share=0.5,
            ),
        ),
        *kepler("show.pose"),
        ui.window(title="Kepler K2", screen=0, rect=(0, 0, 100, 100)),
    )
