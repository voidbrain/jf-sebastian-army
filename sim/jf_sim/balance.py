"""The controller of stage 1: it holds the legs in one pose, balances and follows points on the floor.

It knows the robot as it is drawn, and what the sensors tell. Where it is, it works out from its wheels and
its turning. The gains were found by trying, on the invented robot.
"""

import math
from dataclasses import replace

from .motors import drive
from .pose import places, turned, whole
from .robot import Joint, Robot, Wheel
from .sensors import Readings, leaning

# How much each reading of the acceleration counts in the tilt; the rest is the turning, summed up.
TRUST = 0.002
# Torque of each wheel, for the tilt, its speed, the way and the speed along the floor.
PER_RAD, PER_RAD_S, PER_M, PER_M_S = 1.2, 0.08, 0.6, 0.4
# Torque between the wheels, for the speed of turning.
PER_TURN = 0.02
# A leg joint is held as by a spring with a damper.
STIFF_NM_RAD, DAMP_NMS_RAD = 20.0, 0.3

FASTEST_M_S = 0.35
SPEEDS_UP_M_S2 = 0.4
TURNS_RAD_S = 1.5
REACHED_M = 0.05


class Balance:
    def __init__(self, robot: Robot, pose: dict[str, float], points: tuple | list = ()):
        self.robot = robot
        self.pose = pose
        self.points = list(points)
        parts = {part.id: part for part in robot.parts}
        self.wheels = [joint for joint in robot.joints if isinstance(parts[joint.child].shape, Wheel)]
        self.radius = parts[self.wheels[0].child].shape.radius_m
        above = {joint.child: joint for joint in robot.joints}
        self.leg = {wheel.id: _up(above, wheel) for wheel in self.wheels}
        # The body leans so far that the weight is above the wheels.
        turn, shift = places(robot, pose)[self.wheels[0].child]
        axle = [a + b for a, b in zip(turned(turn, parts[self.wheels[0].child].centre_m), shift, strict=True)]
        weight = whole(robot, pose).centre_m
        self.lean = -math.atan2(weight[0] - axle[0], weight[2] - axle[2])
        self.off = (0.0, 0.0, 0.0)
        self.tilt: float | None = None
        self.roll = self.time = 0.0
        self.rolled: float | None = None
        self.x = self.y = self.heading = 0.0
        self.way = self.wanted_way = self.wanted_speed = 0.0

    def rest(self, still: list[Readings]) -> None:
        """Held still before it is let go, it learns what its sensors tell when nothing turns."""
        self.off = _means([now.turning_rad_s for now in still])
        self.tilt, self.roll = leaning(_means([now.acceleration_m_s2 for now in still]))

    def drive(self, now: Readings) -> dict[str, float]:
        """The share of the voltage for each motor."""
        turning = tuple(value - off for value, off in zip(now.turning_rad_s, self.off, strict=True))
        return self._drive(replace(now, turning_rad_s=turning))

    def _drive(self, now: Readings) -> dict[str, float]:
        self._feel(now)
        speed = self.radius * (now.turning_rad_s[1] + self._mean(now.speeds_rad_s))
        turn = self._steer(now.time_s - self.time)
        self.time = now.time_s
        balance = (
            PER_RAD * (self.tilt - self.lean)
            + PER_RAD_S * now.turning_rad_s[1]
            + PER_M * (self.way - self.wanted_way)
            + PER_M_S * (speed - self.wanted_speed)
        )
        twist = PER_TURN * (turn - now.turning_rad_s[2])
        wanted = {
            joint.id: STIFF_NM_RAD * (self.pose.get(joint.id, 0) - now.angles_rad[joint.id])
            - DAMP_NMS_RAD * now.speeds_rad_s[joint.id]
            for joint in self.robot.joints
        }
        for wheel in self.wheels:
            wanted[wheel.id] = balance - twist * math.copysign(1, wheel.position_m[1])
        return {j.id: drive(j, wanted[j.id], now.speeds_rad_s[j.id]) for j in self.robot.joints}

    def _feel(self, now: Readings) -> None:
        """Tilt, way and place, from the readings."""
        tilt, roll = leaning(now.acceleration_m_s2)
        step = now.time_s - self.time
        if self.tilt is None:
            self.tilt = tilt
        self.tilt = (1 - TRUST) * (self.tilt + now.turning_rad_s[1] * step) + TRUST * tilt
        self.roll = (1 - TRUST) * (self.roll + now.turning_rad_s[0] * step) + TRUST * roll
        rolled = self.radius * (self.tilt + self._mean(now.angles_rad))
        moved = rolled - (rolled if self.rolled is None else self.rolled)
        self.rolled = rolled
        self.way += moved
        self.heading += now.turning_rad_s[2] * step
        self.x += moved * math.cos(self.heading)
        self.y += moved * math.sin(self.heading)

    def _steer(self, step: float) -> float:
        """Move the wanted way on towards the next point, and give the wanted speed of turning."""
        while self.points and math.dist(self.points[0], (self.x, self.y)) < REACHED_M:
            self.points.pop(0)
        goal, turn = 0.0, 0.0
        if self.points:
            x, y = self.points[0]
            away = math.dist((x, y), (self.x, self.y))
            off = math.remainder(math.atan2(y - self.y, x - self.x) - self.heading, math.tau)
            turn = max(-TURNS_RAD_S, min(TURNS_RAD_S, 3 * off))
            # It turns on the spot first, and slows down before it arrives.
            goal = min(FASTEST_M_S, away) * max(0.0, math.cos(off)) ** 4
        change = SPEEDS_UP_M_S2 * step
        self.wanted_speed += max(-change, min(change, goal - self.wanted_speed))
        self.wanted_way += self.wanted_speed * step
        return turn

    def _mean(self, values: dict[str, float]) -> float:
        """How far the wheels have turned against the body, all joints of a leg together."""
        return sum(values[name] for wheel in self.wheels for name in self.leg[wheel.id]) / len(self.wheels)


def _means(rows: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    x, y, z = (sum(values) / len(rows) for values in zip(*rows, strict=True))
    return x, y, z


def _up(above: dict[str, Joint], joint: Joint) -> list[str]:
    """This joint and those between it and the body."""
    names = [joint.id]
    while joint.parent in above:
        joint = above[joint.parent]
        names.append(joint.id)
    return names
