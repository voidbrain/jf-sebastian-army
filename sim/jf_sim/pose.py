"""Where the parts of a robot are when its joints stand at given angles, and what the whole weighs there."""

import math
from dataclasses import dataclass

from .robot import Robot, Vector

Matrix = tuple[Vector, Vector, Vector]
LEVEL: Matrix = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


@dataclass(frozen=True)
class Whole:
    mass_kg: float
    centre_m: Vector
    inertia_kg_m2: Matrix


def times(a: Matrix, b: Matrix) -> Matrix:
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def turned(turn: Matrix, vector: Vector) -> Vector:
    return tuple(sum(turn[i][k] * vector[k] for k in range(3)) for i in range(3))


def about(axis: Vector, angle: float) -> Matrix:
    """The turn by an angle about an axis of length 1."""
    x, y, z = axis
    cos, sin = math.cos(angle), math.sin(angle)
    rest = 1 - cos
    return (
        (cos + x * x * rest, x * y * rest - z * sin, x * z * rest + y * sin),
        (y * x * rest + z * sin, cos + y * y * rest, y * z * rest - x * sin),
        (z * x * rest - y * sin, z * y * rest + x * sin, cos + z * z * rest),
    )


def places(robot: Robot, angles: dict[str, float]) -> dict[str, tuple[Matrix, Vector]]:
    """For each part, how a point of the drawing moves with it: a turn, then a shift. The root stays."""
    unknown = angles.keys() - {joint.id for joint in robot.joints}
    if unknown:
        raise ValueError(f"The robot {robot.name} has no joint {', '.join(sorted(unknown))}.")
    by_child = {joint.child: joint for joint in robot.joints}
    found = {robot.root.id: (LEVEL, (0, 0, 0))}
    for part in robot.parts[1:]:
        joint = by_child[part.id]
        turn, shift = found[joint.parent]
        own = times(turn, about(joint.axis, angles.get(joint.id, 0)))
        # The joint itself does not move against its parent.
        there, kept = turned(turn, joint.position_m), turned(own, joint.position_m)
        found[part.id] = (own, tuple(there[i] + shift[i] - kept[i] for i in range(3)))
    return found


def whole(robot: Robot, angles: dict[str, float]) -> Whole:
    """Mass, centre of mass and inertia about it, of the robot in this pose."""
    at = places(robot, angles)
    centres = {}
    for part in robot.parts:
        turn, shift = at[part.id]
        centres[part.id] = tuple(a + b for a, b in zip(turned(turn, part.centre_m), shift, strict=True))
    mass = sum(part.mass_kg for part in robot.parts)
    centre = tuple(sum(part.mass_kg * centres[part.id][i] for part in robot.parts) / mass for i in range(3))
    total = [[0.0] * 3 for _ in range(3)]
    for part in robot.parts:
        turn = at[part.id][0]
        xx, yy, zz, xy, xz, yz = part.inertia_kg_m2
        own = times(times(turn, ((xx, xy, xz), (xy, yy, yz), (xz, yz, zz))), tuple(zip(*turn, strict=True)))
        away = [centres[part.id][i] - centre[i] for i in range(3)]
        square = sum(value * value for value in away)
        for i in range(3):
            for j in range(3):
                total[i][j] += own[i][j] + part.mass_kg * ((square if i == j else 0) - away[i] * away[j])
    return Whole(mass, centre, tuple(map(tuple, total)))
