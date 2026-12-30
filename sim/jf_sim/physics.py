"""Robots simulated with MuJoCo: one robot in one world, and the runs the worker can ask for."""

import math
from collections.abc import Callable, Iterator
from dataclasses import replace

import mujoco

from .invented import design
from .mjcf import STEP_S, write_model
from .robot import Robot, read_robot
from .scenarios import Variation, variations
from .worlds import World, flat

PROGRESS_EVERY = round(1 / STEP_S)


class Simulation:
    """A robot in a world, standing as it is drawn. It moves only by `step`."""

    def __init__(self, robot: Robot, world: World):
        self.robot = robot
        self.model = mujoco.MjModel.from_xml_string(write_model(robot, world))
        self.data = mujoco.MjData(self.model)
        self._root = self.model.body(robot.root.id).id
        mujoco.mj_forward(self.model, self.data)

    def step(self, drive: dict[str, float]) -> None:
        """One step, with each motor given its share of the voltage, from -1 to 1; one not named gets 0."""
        for joint in self.robot.joints:
            self.data.actuator(joint.id).ctrl[0] = drive.get(joint.id, 0)
        mujoco.mj_step(self.model, self.data)

    def angle(self, joint: str) -> float:
        return float(self.data.joint(joint).qpos[0])

    def speed(self, joint: str) -> float:
        return float(self.data.joint(joint).qvel[0])

    @property
    def time_s(self) -> float:
        return self.data.time

    @property
    def height_m(self) -> float:
        """Of the centre of the body above the floor."""
        return float(self.data.xipos[self._root][2])

    @property
    def tilt_rad(self) -> float:
        """Between the upright of the body and the vertical."""
        return math.acos(max(-1.0, min(1.0, float(self.data.xmat[self._root][8]))))

    @property
    def deepest_m(self) -> float:
        """How far one thing is inside another now."""
        return max((-float(contact.dist) for contact in self.data.contact), default=0.0)

    @property
    def warnings(self) -> int:
        """How often MuJoCo has warned: numbers that blew up, or memory that was too small."""
        return sum(int(warning.number) for warning in self.data.warning)


def varied(robot: Robot, variation: Variation) -> Robot:
    """The same robot, a little lighter or heavier."""
    parts = tuple(
        replace(
            part,
            mass_kg=part.mass_kg * variation.mass,
            inertia_kg_m2=tuple(value * variation.mass for value in part.inertia_kg_m2),
        )
        for part in robot.parts
    )
    return replace(robot, parts=parts)


def simulate(request: dict, stopping: Callable[[], bool]) -> Iterator[dict]:
    """Yield progress messages and one report; return early, without a report, when asked to stop.

    The one scenario so far is `motors-off`: the robot is let go as it is drawn, and falls over. It passes
    when MuJoCo warns of nothing and nothing sinks into the floor or another part. That says the model is
    sound, not that the robot can stand.
    """
    robot = read_robot(design())
    if request["bot"] != robot.name:
        raise ValueError(f"MuJoCo runs no bot called {request['bot']}. Use {robot.name}.")
    if request["scenario"] != "motors-off":
        raise ValueError(f"There is no scenario called {request['scenario']}. Use motors-off.")
    variation = variations(request["seed"], 1)[0]
    world = flat(friction=0.8 * variation.friction)
    simulation = Simulation(varied(robot, variation), world)
    deepest = 0.0
    for step in range(1, max(1, round(request["durationS"] / STEP_S)) + 1):
        if stopping():
            return
        simulation.step({})
        deepest = max(deepest, simulation.deepest_m)
        if step % PROGRESS_EVERY == 0:
            yield {"type": "progress", "run": request["run"], "simulatedS": step * STEP_S}
    yield {
        "type": "report",
        "run": request["run"],
        # What ran, by its own name.
        "bot": robot.name,
        "simulator": "mujoco",
        "scenario": "motors-off",
        "seed": request["seed"],
        "passed": simulation.warnings == 0 and deepest < 0.005,
        "measures": {
            "warnings": simulation.warnings,
            "deepestM": deepest,
            "finalTiltRad": simulation.tilt_rad,
            "finalHeightM": simulation.height_m,
        },
    }
