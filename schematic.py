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


def flight_layout(with_record):
    def graph(signals, name, low=None, high=None, **more):
        ranges = {} if low is None else {"auto_y_range": False, "y_min": low, "y_max": high}
        return ui.graph(signals, name=name, **ranges, **more)

    def beside(signal):
        return f"flight.{signal}, kepler.{signal}" if with_record else f"kepler.{signal}"

    roll = "kepler.pointing_error[0]"
    colors = {"colors": [MODEL]}
    if with_record:
        roll, colors = f"flight.roll, {roll}", {"colors": [FLIGHT, MODEL]}
    view = ui.viewport(
        name="Pointing error, 1000 times larger",
        fov=40.0,
        pos="(0,0,0,1, 9,9,6)",
        look_at="(0,0,0,1, 0,0,0)",
        show_grid=False,
        active=True,
    )
    return ui.schematic(
        ui.hsplit(
            ui.vsplit(
                view,
                graph("kepler.starlight", "Light from a centre and an edge star", 0.95, 1.01),
                graph("kepler.fsw[5]", "Guide stars used", 0.0, 4.5),
            ),
            ui.vsplit(
                graph(
                    roll, "Roll, arcsec (white Kepler, orange this program)", -40.0, 40.0, **colors
                ),
                graph(beside("wheel_rpm"), "Wheel speeds, rpm"),
                graph(
                    "kepler.fsw[0]", "Mode: 0 coarse 1 fine 2 tweak 3 resat 4 recover", -0.2, 4.2
                ),
                graph("kepler.fuel_used", "Hydrazine used, g"),
            ),
        ),
        ui.object_3d("show.pose", mesh=ui.box(4.7, 2.0, 2.0, color=ui.color(200, 200, 210))),
        ui.object_3d(
            "show.pose.translate_body(-0.6, 1.15, 0.0)",
            mesh=ui.box(3.0, 0.1, 2.7, color=ui.color(30, 60, 140)),
        ),
        ui.vector_arrow(
            "(-3.0, 7.5, 0.0)",
            origin="show.pose",
            name="Sun",
            show_name=False,
            color=ui.color(255, 210, 60),
        ),
    )
