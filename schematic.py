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


def flight_layout():
    return ui.schematic(
        ui.hsplit(
            ui.vsplit(
                ui.graph(
                    "kepler.pointing_error[0], kepler.fsw[2]",
                    name="Roll, arcsec (white true, orange flight estimate)",
                    auto_y_range=False,
                    y_min=-40.0,
                    y_max=40.0,
                    colors=[FLIGHT, MODEL],
                ),
                ui.graph(
                    "kepler.pointing_error[1], kepler.pointing_error[2]",
                    name="Y and Z error, arcsec",
                    auto_y_range=False,
                    y_min=-2.0,
                    y_max=2.0,
                ),
                ui.graph("kepler.wheel_rpm", name="Wheel speed, rpm"),
            ),
            ui.vsplit(
                ui.graph("kepler.fsw[0]", name="Mode: 0 coarse 1 fine 2 tweak 3 resat 4 recover"),
                ui.graph("kepler.fsw[5]", name="Guide stars used"),
                ui.graph("kepler.jet_cmd", name="Thruster on time, ms"),
                ui.graph("kepler.fuel_used", name="Hydrazine used, g"),
            ),
        ),
    )
