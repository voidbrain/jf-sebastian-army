"""What the sensors of a robot tell a controller. It is all a controller gets."""

import math
from dataclasses import dataclass

from .robot import Vector


@dataclass(frozen=True)
class Readings:
    time_s: float
    # Of the inertial sensor, along its own axes. At rest the acceleration points up, against the weight.
    acceleration_m_s2: Vector
    turning_rad_s: Vector
    # By the name of the joint.
    angles_rad: dict[str, float]
    speeds_rad_s: dict[str, float]


def leaning(acceleration: Vector) -> tuple[float, float]:
    """Forwards and to the right side down, from where the weight pulls."""
    x, y, z = acceleration
    return math.atan2(-x, z), math.atan2(y, math.hypot(x, z))


@dataclass(frozen=True)
class Noise:
    """How far a reading strays from the truth, as a standard deviation."""

    acceleration_m_s2: float
    turning_rad_s: float
    angle_rad: float
    speed_rad_s: float


# Estimates of the right order for small cheap sensors, not measured: F-002-T03 gives each its source.
# How far the turning is off for a whole run is in scenarios.py. Not in here yet: a sensor that drifts while
# it runs, or answers late.
NOISE = Noise(acceleration_m_s2=0.05, turning_rad_s=0.005, angle_rad=0.002, speed_rad_s=0.05)
