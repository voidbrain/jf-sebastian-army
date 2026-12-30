"""Robots simulated with MuJoCo: one robot in one world, and the runs the worker can ask for."""

import math
import random
from collections.abc import Callable, Iterator
from dataclasses import replace

import mujoco

from .invented import design
from .mjcf import STEP_S, write_model
from .robot import Robot, Wheel, read_robot
from .scenarios import Moment, Variation, variations
from .sensors import NOISE, Readings
from .worlds import World, flat

PROGRESS_EVERY = round(1 / STEP_S)


class Simulation:
    """A robot in a world, standing as it is drawn. It moves only by `step`.

    A controller gets what `read` gives; everything else here is for judges and tests.
    """

    def __init__(self, robot: Robot, world: World, variation: Variation | None = None):
        self.robot = robot
        self.model = mujoco.MjModel.from_xml_string(write_model(robot, world))
        self.data = mujoco.MjData(self.model)
        self._root = self.model.body(robot.root.id).id
        self._noise = variation.noise if variation else 0.0
        self._chance = random.Random(variation.seed if variation else 0)  # noqa: S311 - not a secret
        mujoco.mj_forward(self.model, self.data)

    def place(self, pose: dict[str, float], tilt_rad: float) -> None:
        """Before the first step: put it on its wheels in this pose, tilted about y."""
        for joint, angle in pose.items():
            self.data.joint(joint).qpos[0] = angle
        half = tilt_rad / 2
        self.data.qpos[:7] = [0, 0, 0, math.cos(half), 0, math.sin(half), 0]
        mujoco.mj_kinematics(self.model, self.data)
        wheels = [part for part in self.robot.parts if isinstance(part.shape, Wheel)]
        x = sum(float(self.data.body(wheel.id).xipos[0]) for wheel in wheels) / len(wheels)
        lowest = min(float(self.data.body(wheel.id).xipos[2]) - wheel.shape.radius_m for wheel in wheels)
        # A hair into the floor, so that rounding never leaves it hanging above.
        self.data.qpos[0], self.data.qpos[2] = -x, -lowest - 1e-7
        mujoco.mj_forward(self.model, self.data)

    def read(self) -> Readings:
        """What the sensors tell now, each a little wrong."""

        def near(value: float, noise: float) -> float:
            return float(value) + self._chance.gauss(0, noise * self._noise)

        imu = next(sensor.id for sensor in self.robot.sensors if sensor.kind == "inertial")
        acceleration = self.data.sensor(f"{imu}-acceleration").data
        if self.time_s == 0:
            # Held still until it is let go: it feels its weight, and not the fall that is about to begin.
            acceleration = -self.data.site(imu).xmat.reshape(3, 3).T @ self.model.opt.gravity
        joints = [joint.id for joint in self.robot.joints]
        return Readings(
            time_s=self.time_s,
            acceleration_m_s2=tuple(near(value, NOISE.acceleration_m_s2) for value in acceleration),
            turning_rad_s=tuple(
                near(value, NOISE.turning_rad_s) for value in self.data.sensor(f"{imu}-turning").data
            ),
            angles_rad={joint: near(self.angle(joint), NOISE.angle_rad) for joint in joints},
            speeds_rad_s={joint: near(self.speed(joint), NOISE.speed_rad_s) for joint in joints},
        )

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
    def moment(self) -> Moment:
        x, y, z = (float(value) for value in self.data.xipos[self._root])
        return Moment(self.time_s, x, y, z, self.tilt_rad)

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
