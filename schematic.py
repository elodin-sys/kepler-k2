"""Editor layouts."""

from elodin import ui

FLIGHT = ui.color(235, 235, 235)
MODEL = ui.color(255, 150, 40)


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
            pair("roll", "Roll, arcsec (white flight, orange model)", -40.0, 40.0),
            pair("wheel_rpm[0]", "Wheel 1, rpm", 2500.0, 5000.0),
            pair("wheel_rpm[1]", "Wheel 3, rpm", -5000.0, -2500.0),
        ),
    )
