"""From a design to the robot a simulator will be given."""

import math
from copy import deepcopy

import pytest

from jf_sim.invented import WHEEL_RADIUS, design
from jf_sim.robot import Robot, Wheel, read_robot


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
