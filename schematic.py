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
    def graph(signals, name, low, high, **more):
        return ui.graph(signals, name=name, auto_y_range=False, y_min=low, y_max=high, **more)

    roll, wheels = "kepler.pointing_error[0]", "kepler.wheel_rpm"
    title, colors = "Roll, arcsec", [MODEL]
    if with_record:
        roll, wheels = f"flight.roll, {roll}", f"flight.wheel_rpm, {wheels}"
        title, colors = "Roll, arcsec (white: Kepler)", [FLIGHT, MODEL]
    view = ui.viewport(
        name="Pointing error x1000",
        fov=40.0,
        pos="(0,0,0,1, 10,10,6)",
        look_at="(0,0,0,1, 0,0,0)",
        show_grid=False,
        active=True,
    )
    return ui.schematic(
        ui.hsplit(
            ui.vsplit(
                view,
                graph("kepler.starlight", "Light, centre and edge star", 0.93, 1.02),
                share=0.4,
            ),
            ui.vsplit(
                graph(roll, title, -40.0, 40.0, colors=colors),
                graph(
                    wheels,
                    "Wheels, rpm",
                    -5200.0,
                    5200.0,
                    colors=[c for c in colors for _ in range(2)],
                ),
                ui.hsplit(
                    graph("kepler.fsw[0], kepler.fsw[5]", "Mode and stars", 0.0, 5.0),
                    graph("kepler.fuel_used", "Hydrazine, g", 0.0, 40.0),
                ),
                share=0.6,
            ),
        ),
        ui.object_3d("show.pose", mesh=ui.box(4.7, 2.7, 2.7, color=ui.color(200, 200, 210))),
        ui.vector_arrow(
            "(-3.0, 7.5, 0.0)",
            origin="show.pose",
            name="Sun",
            show_name=False,
            color=ui.color(255, 210, 60),
        ),
    )
