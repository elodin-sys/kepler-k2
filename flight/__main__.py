"""python -m flight: answers each sensor packet with one command packet."""

import argparse
import socket

from flight.modes import FlightProgram
from link import COMMAND_PORT, SENSOR_PORT, Sensors


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--policy", default="predictive")
    args.add_argument("--sensor-port", type=int, default=SENSOR_PORT)
    args.add_argument("--command-port", type=int, default=COMMAND_PORT)
    args = args.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", args.sensor_port))
    program = FlightProgram(args.policy)
    while True:
        sensors = Sensors.unpack(sock.recv(1024))
        if sensors.frame < 0:
            break
        sock.sendto(program.step(sensors).pack(), ("127.0.0.1", args.command_port))


if __name__ == "__main__":
    main()
