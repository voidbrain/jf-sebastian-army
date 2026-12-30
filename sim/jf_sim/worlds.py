"""Worlds as code: functions of sizes, friction, slope and light. The robot starts at 0, looking along x."""

import math
from dataclasses import dataclass

from .robot import Vector


@dataclass(frozen=True)
class Block:
    """A fixed box; `tilt_rad` turns it about y, so that a negative one climbs along x."""

    id: str
    centre_m: Vector
    size_m: Vector
    tilt_rad: float = 0


@dataclass(frozen=True)
class World:
    name: str
    friction: float
    light: float
    blocks: tuple[Block, ...] = ()

    def __post_init__(self):
        if not self.friction > 0 or not 0 <= self.light <= 1:
            raise ValueError(f"The world {self.name} needs a friction above 0 and a light from 0 to 1.")
        if any(not size > 0 for block in self.blocks for size in block.size_m):
            raise ValueError(f"The world {self.name} has a block without a size.")


def flat(friction: float = 0.8, light: float = 0.7) -> World:
    return World("flat", friction, light)


def ramp(
    slope_rad: float = math.radians(10),
    length_m: float = 1.0,
    width_m: float = 1.0,
    start_m: float = 0.5,
    friction: float = 0.8,
    light: float = 0.7,
) -> World:
    """A slope whose upper face starts on the floor at `start_m`, and a level platform at its top."""
    if not 0 < slope_rad < math.pi / 4:
        raise ValueError("A ramp has a slope between 0 and 45 degrees.")
    thick = 0.05
    cos, sin = math.cos(slope_rad), math.sin(slope_rad)
    top_x, top_z = start_m + length_m * cos, length_m * sin
    slope = Block(
        "slope",
        (start_m + length_m / 2 * cos + thick / 2 * sin, 0, length_m / 2 * sin - thick / 2 * cos),
        (length_m, width_m, thick),
        -slope_rad,
    )
    platform = Block("platform", (top_x + 0.5, 0, top_z / 2), (1, width_m, top_z))
    return World("ramp", friction, light, (slope, platform))


def obstacles(
    count: int = 6, gap_m: float = 0.6, side_m: float = 0.1, friction: float = 0.8, light: float = 0.7
) -> World:
    """Posts to drive around, by turns left and right of the straight line."""
    posts = tuple(
        Block(f"post-{i + 1}", ((i + 1) * gap_m, side_m * (1 if i % 2 else -1), 0.15), (side_m, side_m, 0.3))
        for i in range(count)
    )
    return World("obstacles", friction, light, posts)


def bump(
    height_m: float,
    wheel_y_m: float,
    start_m: float = 0.5,
    length_m: float = 0.1,
    friction: float = 0.8,
    light: float = 0.7,
) -> World:
    """A low step from `start_m` on that only the wheel at `wheel_y_m` meets; the other half stays flat."""
    if wheel_y_m == 0:
        raise ValueError("A bump for one wheel lies to one side.")
    # From the middle outwards, so that a robot a little off its line still meets it with one wheel.
    width = 4 * abs(wheel_y_m)
    side = math.copysign(width / 2, wheel_y_m)
    step = Block("bump", (start_m + length_m / 2, side, height_m / 2), (length_m, width, height_m))
    return World("bump", friction, light, (step,))
