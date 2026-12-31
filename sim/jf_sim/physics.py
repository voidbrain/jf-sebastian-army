"""Robots simulated with MuJoCo: one robot in one world, and a camera that looks at it."""

import math
import random
import sys

import mujoco

from .mjcf import write_model
from .robot import Robot, Wheel
from .scenarios import Moment, Variation
from .sensors import NOISE, Readings
from .worlds import World

SIMULATOR = f"mujoco {mujoco.__version__}"
# Without this, MuJoCo writes a warning into MUJOCO_LOG.TXT in whatever folder it runs in.
mujoco.set_mju_user_warning(lambda text: print(f"MuJoCo warned: {text}", file=sys.stderr))
# What a robot is held still for before it is let go, in readings: one second.
STILL = 500
# How far the weight of a part may sit from where it is drawn. A wheel turns true.
BODY_OFF_M, LEG_OFF_M = 0.005, 0.002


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
        self._off = variation.turning_off_rad_s if variation else (0.0, 0.0, 0.0)
        if variation:
            self._vary(variation)
        self._chance = random.Random(variation.seed if variation else 0)  # noqa: S311 - not a secret
        mujoco.mj_forward(self.model, self.data)

    def _vary(self, variation: Variation) -> None:
        """Each part a little lighter or heavier, with its weight a little aside; the shapes stay."""
        for part in self.robot.parts:
            chance = random.Random(f"{variation.seed} {part.id}")  # noqa: S311 - not a secret
            here = self.model.body(part.id).id
            factor = variation.mass * chance.uniform(0.9, 1.1)
            self.model.body_mass[here] *= factor
            self.model.body_inertia[here] *= factor
            most = BODY_OFF_M if part == self.robot.root else LEG_OFF_M
            if not isinstance(part.shape, Wheel):
                self.model.body_ipos[here] += [chance.uniform(-most, most) for _ in range(3)]
        mujoco.mj_setConst(self.model, self.data)

    def hold(self) -> list[Readings]:
        """What the sensors tell in the second in which it is held still, before it is let go."""
        if self.time_s > 0:
            raise ValueError("The robot has been let go: nobody holds it still any more.")
        return [self.read() for _ in range(STILL)]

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
                near(value + off, NOISE.turning_rad_s)
                for value, off in zip(self.data.sensor(f"{imu}-turning").data, self._off, strict=True)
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
        x, y, z = (float(value) for value in self._body)
        # How far its left side is up.
        roll = math.asin(max(-1.0, min(1.0, float(self.data.xmat[self._root][7]))))
        return Moment(self.time_s, x, y, z, self.tilt_rad, roll)

    @property
    def time_s(self) -> float:
        # Whole steps: summed up they are off by a hair, and 30 s would be a little less.
        return round(self.data.time, 6)

    @property
    def _body(self):
        """The middle of its shape: the weight inside it sits elsewhere in every run."""
        return self.data.geom(self.robot.root.id).xpos

    @property
    def height_m(self) -> float:
        """Of the centre of the body above the floor."""
        return float(self._body[2])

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


class Camera:
    """Pictures of a simulation, from the side and a little above; it follows the robot."""

    def __init__(self, simulation: Simulation, width: int = 320, height: int = 240):
        self.width, self.height = width, height
        self._data = simulation.data
        self._renderer = mujoco.Renderer(simulation.model, height, width)
        self._view = mujoco.MjvCamera()
        self._view.type = mujoco.mjtCamera.mjCAMERA_TRACKING
        self._view.trackbodyid = simulation.model.body(simulation.robot.root.id).id
        self._view.distance, self._view.azimuth, self._view.elevation = 1.0, 60, -15

    def frame(self) -> bytes:
        self._renderer.update_scene(self._data, self._view)
        return self._renderer.render().tobytes()
