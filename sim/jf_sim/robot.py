"""A robot between its design and a simulator: bodies, joints, motors and sensors.

`read_robot` takes a design in the form of schema/robot-design.schema.json and refuses, by name, what a
simulator would swallow and get wrong. Nothing here knows a simulator.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA = json.loads((Path(__file__).parents[2] / "schema" / "robot-design.schema.json").read_text("utf-8"))

Vector = tuple[float, float, float]


@dataclass(frozen=True)
class Box:
    size_m: Vector
    tilt_rad: float


@dataclass(frozen=True)
class Wheel:
    radius_m: float
    width_m: float


@dataclass(frozen=True)
class Part:
    id: str
    mass_kg: float
    centre_m: Vector
    inertia_kg_m2: tuple[float, float, float, float, float, float]
    shape: Box | Wheel


@dataclass(frozen=True)
class Joint:
    """A driven hinge. `angle_rad` is None for one that turns without end."""

    id: str
    parent: str
    child: str
    position_m: Vector
    axis: Vector
    motor: str
    angle_rad: tuple[float, float] | None
    speed_rad_s: float
    torque_nm: float


@dataclass(frozen=True)
class Sensor:
    id: str
    kind: str
    part: str
    position_m: Vector
    direction: Vector


@dataclass(frozen=True)
class Robot:
    """`parts` starts with the root; every other part comes after the one that carries it."""

    name: str
    parts: tuple[Part, ...]
    joints: tuple[Joint, ...]
    sensors: tuple[Sensor, ...]

    @property
    def root(self) -> Part:
        return self.parts[0]


def read_robot(design: object) -> Robot:
    """The robot of a design; ValueError says what is wrong and where."""
    try:
        json.dumps(design, allow_nan=False)
    except ValueError:
        # A schema lets NaN pass every limit.
        raise ValueError("The design holds a number that is not finite.") from None
    error = min(
        Draft202012Validator(SCHEMA).iter_errors(design), key=lambda e: list(map(str, e.path)), default=None
    )
    if error:
        raise ValueError(f"{_place(design, list(error.absolute_path))}: {error.message}.")
    parts = {part["id"]: _part(part) for part in _named_once("part", design["parts"])}
    joints = [_joint(joint) for joint in _named_once("joint", design["joints"])]
    sensors = tuple(
        Sensor(
            s["id"],
            s["kind"],
            s["part"],
            tuple(s["positionM"]),
            _unit(f"The sensor {s['id']}", s["direction"]),
        )
        for s in _named_once("sensor", design["sensors"])
    )
    for what, name, part in [
        *(("joint", joint.id, end) for joint in joints for end in (joint.parent, joint.child)),
        *(("sensor", sensor.id, sensor.part) for sensor in sensors),
    ]:
        if part not in parts:
            raise ValueError(f"The {what} {name} names a part that is not there: {part}.")
    ordered = _tree(design["name"], parts, joints)
    return Robot(design["name"], ordered, tuple(joints), sensors)


def _place(design: object, path: list) -> str:
    """`The joint left-knee, speedRadS`: where in the design an error is, in the names of the design."""
    if len(path) < 2:
        return "The design" + "".join(f", {step}" for step in path)
    kind, index, *rest = path
    item = design[kind][index]
    name = item.get("id", f"number {index + 1}") if isinstance(item, dict) else f"number {index + 1}"
    return f"The {kind.removesuffix('s')} {name}" + "".join(f", {step}" for step in rest)


def _named_once(what: str, items: list[dict]) -> list[dict]:
    seen = set()
    for item in items:
        if item["id"] in seen:
            raise ValueError(f"The {what} {item['id']} is there twice.")
        seen.add(item["id"])
    return items


def _unit(what: str, vector: list[float]) -> Vector:
    length = math.hypot(*vector)
    if length == 0:
        raise ValueError(f"{what} has a direction of length 0.")
    return tuple(value / length for value in vector)


def _part(part: dict) -> Part:
    xx, yy, zz, xy, xz, yz = inertia = part["inertiaKgM2"]
    # Sylvester's criterion for a positive matrix. And no moment of a solid exceeds the other two together.
    minors = (
        xx,
        xx * yy - xy * xy,
        xx * (yy * zz - yz * yz) - xy * (xy * zz - yz * xz) + xz * (xy * yz - yy * xz),
    )
    if min(minors) <= 0 or 2 * max(xx, yy, zz) > (xx + yy + zz) * (1 + 1e-9):
        raise ValueError(f"The part {part['id']} has an inertia no solid can have.")
    shape = part["shape"]
    form = (
        Box(tuple(shape["sizeM"]), shape["tiltRad"])
        if shape["kind"] == "box"
        else Wheel(shape["radiusM"], shape["widthM"])
    )
    return Part(part["id"], part["massKg"], tuple(part["centreM"]), tuple(inertia), form)


def _joint(joint: dict) -> Joint:
    angle = None if joint["angleRad"] == "free" else tuple(joint["angleRad"])
    if angle and not angle[0] <= 0 <= angle[1]:
        raise ValueError(f"The joint {joint['id']} cannot stand as drawn: 0 is outside its angles.")
    if angle and angle[0] == angle[1]:
        raise ValueError(f"The joint {joint['id']} cannot move: its two angles are the same.")
    return Joint(
        id=joint["id"],
        parent=joint["parent"],
        child=joint["child"],
        position_m=tuple(joint["positionM"]),
        axis=_unit(f"The joint {joint['id']}", joint["axis"]),
        motor=joint["motor"],
        angle_rad=angle,
        speed_rad_s=joint["speedRadS"],
        torque_nm=joint["torqueNm"],
    )


def _tree(name: str, parts: dict[str, Part], joints: list[Joint]) -> tuple[Part, ...]:
    """The parts from the root outwards; one tree, or ValueError."""
    carried = [joint.child for joint in joints]
    for part in parts:
        if carried.count(part) > 1:
            raise ValueError(f"The part {part} hangs on more than one joint.")
    roots = [part for part in parts if part not in carried]
    ordered = roots[:1]
    for part in ordered:
        ordered += [joint.child for joint in joints if joint.parent == part]
    loose = [part for part in parts if part not in ordered]
    if loose:
        raise ValueError(
            f"The robot {name} is not in one piece: nothing joins {', '.join(loose)} to the rest."
        )
    return tuple(parts[part] for part in ordered)
