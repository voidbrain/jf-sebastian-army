"""A robot between its design and a simulator: bodies, joints, motors and sensors.

`read_robot` takes a design in the form of schema/robot-design.schema.json and refuses, by name, what a
simulator would swallow and get wrong. Nothing here knows a simulator.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

SCHEMA = json.loads((Path(__file__).parents[2] / "schema" / "robot-design.schema.json").read_text("utf-8"))
MAX_BYTES = 256 * 1024
MAX_MESSAGE = 300
# How far beyond the limit an inertia may be, in parts of the sum of its moments. A flat plate is on the limit,
# and writing it with six digits moves it by up to 3.5 millionths.
FORGIVEN = 5e-6
# So far beyond, it may be a solid written with two or three digits.
ROUNDED = 1e-2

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
        _refuse_no_json(design)
        error = min(
            Draft202012Validator(SCHEMA).iter_errors(design),
            key=lambda e: list(map(str, e.path)),
            default=None,
        )
        if error:
            raise ValueError(f"{_place(design, list(error.absolute_path))}: {_reason(error)}.")
    except RecursionError:
        raise ValueError("The design is nested too deeply.") from None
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


def _refuse_no_json(design: object) -> None:
    """What no schema sees: NaN passes every limit, and the size of the whole has none."""
    try:
        size = len(json.dumps(design, allow_nan=False))
    except ValueError as error:
        # Python writes no whole number of more than 4,300 digits.
        wrong = "too long to read" if "digits" in str(error) else "that is not finite"
        raise ValueError(f"The design holds a number {wrong}.") from None
    if size > MAX_BYTES:
        raise ValueError(f"The design is larger than {MAX_BYTES // 1024} KiB.")


def _reason(error: ValidationError) -> str:
    """Why the schema refuses it, without repeating more than a few words of what was sent."""
    if error.validator == "maxItems":
        return f"there are {len(error.instance)}, and {error.validator_value} is the most"
    sent = repr(error.instance)
    message = error.message.replace(sent, sent[:40] + "...") if len(sent) > 60 else error.message
    return message if len(message) <= MAX_MESSAGE else message[:MAX_MESSAGE] + "..."


def _place(design: object, path: list) -> str:
    """`The joint left-knee, speedRadS`: where in the design an error is, in the names of the design."""
    if len(path) < 2:
        return "The design" + "".join(f", {step}" for step in path)
    kind, index, *rest = path
    item = design[kind][index]
    name = item.get("id") if isinstance(item, dict) else None
    if not isinstance(name, str) or len(name) > 64 or not name.isprintable():
        name = f"number {index + 1}"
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


def _is_positive(xx: float, yy: float, zz: float, xy: float, xz: float, yz: float) -> bool:
    """Whether all three principal values of this matrix are above 0 (Sylvester's criterion)."""
    return (
        xx > 0
        and xx * yy - xy * xy > 0
        and xx * (yy * zz - yz * yz) - xy * (xy * zz - yz * xz) + xz * (xy * yz - yy * xz) > 0
    )


def _is_of_a_solid(inertia: list[float], forgiven: float = FORGIVEN) -> bool:
    """Whether the principal moments are above 0, and none exceeds the other two together.

    The second is asked of the matrix as a whole, for its entries change when the solid is turned: half the
    sum of the moments, less each principal moment, may not be below 0.
    """
    total = sum(inertia[:3])
    if total <= 0:
        return False
    xx, yy, zz, xy, xz, yz = (value / total for value in inertia)
    half = 0.5 + forgiven
    return _is_positive(xx, yy, zz, xy, xz, yz) and _is_positive(
        half - xx, half - yy, half - zz, -xy, -xz, -yz
    )


def _part(part: dict) -> Part:
    inertia = part["inertiaKgM2"]
    if not _is_of_a_solid(inertia):
        wrong = f"The part {part['id']} has an inertia no solid can have"
        if _is_of_a_solid(inertia, ROUNDED):
            wrong += ", but it misses by little. If it was rounded, write at least 6 significant digits"
        raise ValueError(f"{wrong}.")
    shape = part["shape"]
    form = (
        Box(tuple(shape["sizeM"]), shape["tiltRad"])
        if shape["kind"] == "box"
        else Wheel(shape["radiusM"], shape["widthM"])
    )
    return Part(part["id"], part["massKg"], tuple(part["centreM"]), tuple(inertia), form)


def _joint(joint: dict) -> Joint:
    angle = None if joint["angleRad"] == "free" else tuple(joint["angleRad"])
    if angle and angle[0] > angle[1]:
        raise ValueError(f"The joint {joint['id']} has its angles reversed: {angle[0]}, then {angle[1]}.")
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
