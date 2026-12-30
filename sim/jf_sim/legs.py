"""The controller of stage 2: stage 1, on legs that stand up, crouch and keep the body level.

The wheels stay below the hips, whatever the height: the knee bends twice as far as the hip, the other way.
"""

import math

from .balance import TRUST, Balance
from .robot import Robot
from .sensors import Readings

# How fast the hips go up or down.
RISES_M_S = 0.06
# How fast the legs answer a body that leans sideways, for each radian; and how much longer one may be.
LEVELS_PER_S, MOST_M = 3.0, 0.04
# Of the range of a joint, what the legs keep free at each end.
SPARE_RAD = 0.1
STEPS = 20


class Legs(Balance):
    def __init__(self, robot: Robot, heights: tuple | list, points: tuple | list = ()):
        """`heights` says from when on the hips are to be how high above the axles: (seconds, metres), ..."""
        joints = {joint.id: joint for joint in robot.joints}
        super().__init__(robot, {}, points)
        self.sides = [[joints[name] for name in reversed(names)] for names in self.leg.values()]
        hip, knee, axle = self.sides[0]
        # Along the leg alone: the wheel sits beside it.
        ends = [(joint.position_m[0], joint.position_m[2]) for joint in (hip, knee, axle)]
        upper, lower = math.dist(ends[0], ends[1]), math.dist(ends[1], ends[2])
        if not math.isclose(upper, lower, rel_tol=0.01):
            raise ValueError(f"The joint {knee.id} is not in the middle of its leg, as it has to be.")
        self.length = upper + lower
        self.drawn = math.acos((hip.position_m[2] - axle.position_m[2]) / self.length)
        most = min(max(hip.angle_rad), -min(hip.angle_rad), max(knee.angle_rad) / 2, -min(knee.angle_rad) / 2)
        self.lowest = self.length * math.cos(self.drawn + most - SPARE_RAD)
        self.highest = self.length * math.cos(max(0.0, self.drawn - most + SPARE_RAD))
        self.heights = list(heights)
        self.height = self._within(self.heights[0][1])
        self.levels = True
        self.roll = self.longer = 0.0
        # Where the weight is follows from the height: worked out once, and read between two steps.
        span = self.highest - self.lowest
        self.leans = [
            Balance(robot, self._pose([self.lowest + span * i / STEPS] * 2)).lean for i in range(STEPS + 1)
        ]
        self._stand()

    def drive(self, now: Readings) -> dict[str, float]:
        step = now.time_s - self.time
        while len(self.heights) > 1 and self.heights[1][0] <= now.time_s:
            self.heights.pop(0)
        change = RISES_M_S * step
        self.height += max(-change, min(change, self._within(self.heights[0][1]) - self.height))
        x, y, z = now.acceleration_m_s2
        leaning = math.atan2(y, math.hypot(x, z))
        self.roll = (1 - TRUST) * (self.roll + now.turning_rad_s[0] * step) + TRUST * leaning
        if self.levels:
            track = 2 * abs(self.wheels[0].position_m[1])
            self.longer -= LEVELS_PER_S * self.roll * track * step
            self.longer = max(-MOST_M, min(MOST_M, self.longer))
        self._stand()
        return super().drive(now)

    def _stand(self) -> None:
        """The pose and the lean for this height, with the left leg longer by `longer`."""
        halves = [self.longer / 2 * math.copysign(1, hip.position_m[1]) for hip, _, _ in self.sides]
        self.pose = self._pose([self._within(self.height + half) for half in halves])
        at = (self.height - self.lowest) / (self.highest - self.lowest) * STEPS
        below = min(STEPS - 1, int(at))
        self.lean = self.leans[below] + (at - below) * (self.leans[below + 1] - self.leans[below])

    def _within(self, height: float) -> float:
        return max(self.lowest, min(self.highest, height))

    def _pose(self, heights: list[float]) -> dict[str, float]:
        pose = {}
        for (hip, knee, _), height in zip(self.sides, heights, strict=True):
            pose[hip.id] = math.acos(height / self.length) - self.drawn
            pose[knee.id] = -2 * pose[hip.id]
        return pose
