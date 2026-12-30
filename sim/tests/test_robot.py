"""From a design to the robot a simulator will be given."""

import json
import math
import re
from copy import deepcopy
from pathlib import Path

import pytest

from jf_sim.invented import WHEEL_RADIUS, design
from jf_sim.robot import Robot, Wheel, read_robot

SCHEMAS = Path(__file__).parents[2] / "schema"


def robot() -> Robot:
    return read_robot(design())


def test_the_invented_design_is_a_body_with_two_legs_and_six_joints():
    assert [part.id for part in robot().parts][0] == "body"
    chains = {(joint.id, joint.parent, joint.child) for joint in robot().joints}
    assert chains == {
        joint
        for side in ("left", "right")
        for joint in (
            (f"{side}-hip", "body", f"{side}-upper-leg"),
            (f"{side}-knee", f"{side}-upper-leg", f"{side}-lower-leg"),
            (f"{side}-axle", f"{side}-lower-leg", f"{side}-wheel"),
        )
    }
    assert len(robot().parts) == 7


def test_every_part_comes_after_the_one_that_carries_it():
    # Also when the design lists them the other way round.
    turned = design()
    turned["parts"].reverse()
    turned["joints"].reverse()
    order = [part.id for part in read_robot(turned).parts]
    assert order[0] == "body"
    assert all(order.index(joint.parent) < order.index(joint.child) for joint in robot().joints)


def test_only_the_wheels_turn_without_end():
    free = {joint.id for joint in robot().joints if joint.angle_rad is None}
    assert free == {"left-axle", "right-axle"}
    assert all(joint.speed_rad_s > 0 and joint.torque_nm > 0 for joint in robot().joints)


def test_the_sensors_sit_where_the_design_puts_them():
    drawn = {sensor["id"]: sensor for sensor in design()["sensors"]}
    assert {(s.id, s.kind) for s in robot().sensors} == {
        ("imu", "inertial"),
        ("left-eye", "distance"),
        ("right-eye", "distance"),
    }
    for sensor in robot().sensors:
        assert sensor.part == "body"
        assert list(sensor.position_m) == drawn[sensor.id]["positionM"]
        assert math.hypot(*sensor.direction) == pytest.approx(1)
    looks = {sensor.id: sensor.direction for sensor in robot().sensors}
    assert looks["imu"] == (1, 0, 0)
    # Both eyes look ahead, the left one a little to the left.
    assert looks["left-eye"] == pytest.approx((0.957826, 0.287348, 0), abs=1e-6)
    assert looks["right-eye"] == pytest.approx((0.957826, -0.287348, 0), abs=1e-6)


def unmirrored(robot: Robot) -> list[str]:
    """What of the left side the right side does not mirror: y turns round, and with it xy and yz."""

    def turn(vector):
        return (vector[0], -vector[1], vector[2])

    def side(part_id: str) -> str:
        return part_id.replace("left", "right")

    right = {thing.id: thing for thing in (*robot.parts, *robot.joints, *robot.sensors)}
    wrong = []
    for part in (part for part in robot.parts if part.id.startswith("left")):
        twin = right[side(part.id)]
        xx, yy, zz, xy, xz, yz = part.inertia_kg_m2
        if (twin.mass_kg, twin.shape) != (part.mass_kg, part.shape):
            wrong.append(part.id)
        elif twin.centre_m != turn(part.centre_m) or twin.inertia_kg_m2 != (xx, yy, zz, -xy, xz, -yz):
            wrong.append(part.id)
    for joint in (joint for joint in robot.joints if joint.id.startswith("left")):
        twin = right[side(joint.id)]
        limits = (joint.axis, joint.motor, joint.angle_rad, joint.speed_rad_s, joint.torque_nm)
        if (twin.axis, twin.motor, twin.angle_rad, twin.speed_rad_s, twin.torque_nm) != limits:
            wrong.append(joint.id)
        elif (twin.position_m, twin.parent, twin.child) != (
            turn(joint.position_m),
            side(joint.parent),
            side(joint.child),
        ):
            wrong.append(joint.id)
    for sensor in (sensor for sensor in robot.sensors if sensor.id.startswith("left")):
        twin = right[side(sensor.id)]
        if (twin.position_m, twin.direction) != (turn(sensor.position_m), turn(sensor.direction)):
            wrong.append(sensor.id)
    return wrong


def test_left_and_right_mirror_each_other():
    assert unmirrored(robot()) == []


def test_a_leg_that_is_not_the_mirror_of_the_other_is_seen():
    crooked = design()
    crooked["parts"][1]["massKg"] *= 1.01
    crooked["joints"][1]["torqueNm"] *= 1.01
    crooked["joints"][2]["positionM"][1] += 0.001
    assert unmirrored(read_robot(crooked)) == ["left-upper-leg", "left-knee", "left-axle"]


def test_it_stands_on_its_wheels_with_its_weight_above_them():
    parts = robot().parts
    wheels = [part for part in parts if isinstance(part.shape, Wheel)]
    assert all(wheel.centre_m[2] == wheel.shape.radius_m == WHEEL_RADIUS for wheel in wheels)
    mass = sum(part.mass_kg for part in parts)
    centre = [sum(part.mass_kg * part.centre_m[axis] for part in parts) / mass for axis in range(3)]
    assert abs(centre[0]) < 0.01
    assert centre[1] == pytest.approx(0)
    assert centre[2] > 2 * WHEEL_RADIUS


def without(kind: str, index: int, field: str):
    def change(design: dict) -> None:
        del design[kind][index][field]

    return change


def put(kind: str, index: int, field: str, value: object):
    def change(design: dict) -> None:
        design[kind][index][field] = value

    return change


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (without("joints", 1, "speedRadS"), "The joint left-knee: 'speedRadS' is a required property."),
        (without("joints", 0, "angleRad"), "The joint left-hip: 'angleRad' is a required property."),
        (without("joints", 5, "torqueNm"), "The joint right-axle: 'torqueNm' is a required property."),
        (without("parts", 0, "massKg"), "The part body: 'massKg' is a required property."),
        (without("parts", 3, "id"), "The part number 4: 'id' is a required property."),
        (put("joints", 1, "torqueNm", 0), "The joint left-knee, torqueNm: "),
        (put("joints", 1, "angleRad", [0.1, 0.5]), "The joint left-knee cannot stand as drawn"),
        (put("joints", 1, "angleRad", [0, 0]), "The joint left-knee cannot move"),
        (put("joints", 1, "axis", [0, 0, 0]), "The joint left-knee has a direction of length 0."),
        (put("joints", 1, "parent", "tail"), "The joint left-knee names a part that is not there: tail."),
        (
            put("joints", 1, "child", "right-lower-leg"),
            "The part right-lower-leg hangs on more than one joint.",
        ),
        (
            put("joints", 0, "parent", "left-wheel"),
            "nothing joins left-upper-leg, left-lower-leg, left-wheel",
        ),
        (put("joints", 1, "id", "left-hip"), "The joint left-hip is there twice."),
        (put("sensors", 0, "part", "tail"), "The sensor imu names a part that is not there: tail."),
        (
            put("parts", 0, "inertiaKgM2", [1, 1, 3, 0, 0, 0]),
            "The part body has an inertia no solid can have.",
        ),
        (
            put("parts", 0, "inertiaKgM2", [1, 1, 1, 2, 0, 0]),
            "The part body has an inertia no solid can have.",
        ),
        (put("parts", 0, "massKg", math.nan), "The design holds a number that is not finite."),
        # The solid of [1, 1, 3, 0, 0, 0], turned by 45 degrees about y.
        (
            put("parts", 0, "inertiaKgM2", [2, 1, 2, 0, 1, 0]),
            "The part body has an inertia no solid can have.",
        ),
        (put("parts", 0, "massKg", 1e200), "The part body, massKg: 1e+200 is greater than"),
        (
            put("parts", 0, "inertiaKgM2", [1e200, 1e200, 1e200, 0, 0, 0]),
            "The part body, inertiaKgM2, 0: 1e+200",
        ),
        (put("joints", 1, "axis", [0, 10**400, 0]), "The joint left-knee, axis, 1: "),
        (put("joints", 1, "axis", [0, 10**5000, 0]), "The design holds a number too long to read."),
        (
            put("joints", 1, "angleRad", [0.5, -0.5]),
            "The joint left-knee has its angles reversed: 0.5, then -0.5.",
        ),
        (put("parts", 0, "id", "body\n"), "The part number 1, id: 'body\\n' does not match"),
        (put("parts", 0, "colour", "red"), "The part body: Additional properties are not allowed"),
        (lambda design: design.pop("sensors"), "The design: 'sensors' is a required property."),
    ],
)
def test_a_wrong_design_is_refused_by_name(change, words):
    wrong = deepcopy(design())
    change(wrong)
    with pytest.raises(ValueError) as refusal:
        read_robot(wrong)
    assert words in str(refusal.value)


@pytest.mark.parametrize("depth", [100, 1_000, 10_000, 100_000])
def test_a_design_nested_deeply_is_refused_in_few_words(depth):
    nested: list = []
    for _ in range(depth):
        nested = [nested]
    wrong = design()
    wrong["joints"][1]["axis"] = nested
    with pytest.raises(ValueError) as refusal:
        read_robot(wrong)
    assert len(str(refusal.value)) < 500


def test_too_much_is_refused_without_repeating_it():
    wrong = design()
    wrong["parts"] *= 20
    with pytest.raises(ValueError) as refusal:
        read_robot(wrong)
    assert str(refusal.value) == "The design, parts: there are 140, and 100 is the most."
    wrong["name"] = "a" * 1_000_000
    with pytest.raises(ValueError, match=r"^The design is larger than 256 KiB\.$"):
        read_robot(wrong)
    wrong = design()
    wrong["parts"][0]["x" * 100_000] = 1
    with pytest.raises(ValueError, match="^The part body: ") as refusal:
        read_robot(wrong)
    assert len(str(refusal.value)) < 500


def test_a_flat_plate_is_a_solid_at_any_angle():
    # The thinnest there is: one moment is the sum of the other two, and rounding may not refuse it.
    for degrees in range(0, 180, 7):
        cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        xx, zz = 1e-5 * (cos * cos + 3 * sin * sin), 1e-5 * (sin * sin + 3 * cos * cos)
        flat = design()
        flat["parts"][0]["inertiaKgM2"] = [xx, 2e-5, zz, 0, 2e-5 * sin * cos, 0]
        assert read_robot(flat).root.inertia_kg_m2[1] == 2e-5


def patterns(node: object):
    """Every pattern of a schema."""
    if isinstance(node, dict):
        if isinstance(node.get("pattern"), str):
            yield node["pattern"]
        node = list(node.values())
    if isinstance(node, list):
        for value in node:
            yield from patterns(value)


def test_no_name_in_any_schema_may_end_in_a_new_line():
    found = [p for file in SCHEMAS.glob("*.json") for p in patterns(json.loads(file.read_text("utf-8")))]
    assert len(found) >= 3
    # Python lets `$` match before a last new line; Node does not.
    assert [p for p in found if not re.search(p, "run-1") or re.search(p, "run-1\n")] == []


def with_inertia(inertia: list[float]) -> dict:
    changed = design()
    changed["parts"][0]["inertiaKgM2"] = inertia
    return changed


def test_a_flat_plate_written_with_six_digits_is_a_solid():
    # A plate exactly on the limit; writing it with six digits puts it a little beyond.
    read_robot(with_inertia([0.000385728, 0.00100205, 0.00124185, 0.000112746, -0.000118712, 0.000145885]))


def test_no_more_is_forgiven_than_six_digits_need():
    # Beyond the limit by 20 millionths of the sum of the moments: four times what is forgiven.
    with pytest.raises(ValueError, match="no solid can have"):
        read_robot(with_inertia([0.24999, 0.24999, 0.50002, 0, 0, 0]))


def test_an_inertia_that_misses_by_its_rounding_is_told_so():
    # The same kind of plate, written with three digits.
    with pytest.raises(ValueError) as refusal:
        read_robot(with_inertia([0.00068, 0.00037, 0.00051, 0.000116, -8.8e-05, -0.000129]))
    assert str(refusal.value) == (
        "The part body has an inertia no solid can have, but it misses by little. "
        "If it was rounded, write at least 6 significant digits."
    )
    with pytest.raises(ValueError, match=r"no solid can have\.$"):
        read_robot(with_inertia([1, 1, 3, 0, 0, 0]))


def test_the_form_of_a_design_says_how_many_digits_an_inertia_needs():
    form = json.loads((SCHEMAS / "robot-design.schema.json").read_text("utf-8"))
    assert (
        "at least 6 significant digits" in form["$defs"]["part"]["properties"]["inertiaKgM2"]["description"]
    )
