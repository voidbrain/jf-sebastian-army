"""The first controller: it balances with its legs held, and follows points, by its sensors alone."""

import ast
import math
from pathlib import Path

import pytest

from jf_sim import balance, legs, scenarios, worlds
from jf_sim.balance import Balance
from jf_sim.invented import POSES, design
from jf_sim.physics import Simulation, varied
from jf_sim.robot import read_robot
from jf_sim.scenarios import Moment, variations

ROBOT = read_robot(design())
SQUARE = [(2, 0), (2, 2), (0, 2), (0, 0)]


def run(
    pose: str, seconds: float, points=(), seed: int = 1, tilt: float = 0.0, idle: bool = False
) -> list[Moment]:
    """The controller knows the robot of the design; the one it drives is a little different."""
    variation = variations(seed, 1)[0]
    simulation = Simulation(varied(ROBOT, variation), worlds.flat(0.8 * variation.friction), variation)
    simulation.place(POSES[pose], tilt)
    controller = Balance(ROBOT, POSES[pose], points)
    track = [simulation.moment]
    while simulation.time_s < seconds and track[-1].tilt_rad < scenarios.FALLEN_RAD:
        drive = controller.drive(simulation.read())
        simulation.step({} if idle else drive)
        track.append(simulation.moment)
    return track


@pytest.mark.parametrize("pose", ["low", "middle", "high"])
@pytest.mark.parametrize("tilt", [-5, 5])
def test_it_balances_in_every_pose(pose, tilt):
    assert scenarios.balance(run(pose, 30.01, tilt=math.radians(tilt))) is None


@pytest.mark.parametrize("pose", ["low", "middle", "high"])
def test_it_follows_points_on_the_floor_in_every_pose(pose):
    assert scenarios.route(run(pose, 60, SQUARE)) is None


def test_without_the_controller_it_falls():
    assert scenarios.balance(run("middle", 30.01, tilt=math.radians(5), idle=True)) is not None


def test_the_poses_are_three_heights():
    heights = []
    for pose in ("low", "middle", "high"):
        simulation = Simulation(ROBOT, worlds.flat())
        simulation.place(POSES[pose], 0)
        heights.append(simulation.height_m)
        # Placed on its wheels, not above the floor and not in it.
        assert simulation.deepest_m < 1e-6
        assert len(simulation.data.contact) > 0
    assert heights[0] + 0.02 < heights[1] < heights[2] - 0.02


@pytest.mark.parametrize("controller", [balance, legs])
def test_a_controller_sees_its_sensors_and_nothing_of_the_simulation(controller):
    tree = ast.parse(Path(controller.__file__).read_text("utf-8"))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {name.name for node in ast.walk(tree) if isinstance(node, ast.Import) for name in node.names}
    assert imported <= {"math", "balance", "motors", "pose", "robot", "sensors"}


def test_readings_are_noisy_and_repeatable():
    variation = variations(3, 1)[0]
    first, again = (Simulation(ROBOT, worlds.flat(), variation) for _ in range(2))
    exact = Simulation(ROBOT, worlds.flat())
    readings = [first.read() for _ in range(3)]
    assert readings == [again.read() for _ in range(3)]
    assert len({reading.turning_rad_s for reading in readings}) == 3
    assert exact.read() == exact.read()


def test_before_it_is_let_go_it_feels_its_weight():
    simulation = Simulation(ROBOT, worlds.flat())
    simulation.place({}, math.radians(10))
    x, y, z = simulation.read().acceleration_m_s2
    assert (x, y) == (pytest.approx(-9.81 * math.sin(math.radians(10))), pytest.approx(0))
    assert z == pytest.approx(9.81 * math.cos(math.radians(10)))
