"""What of phase 1 can be proven without MuJoCo. That a model loads and steps is proven where MuJoCo is."""

import math
from dataclasses import replace
from xml.etree.ElementTree import Element, fromstring

import pytest

from jf_sim import scenarios, worlds
from jf_sim.invented import WHEEL_RADIUS, design
from jf_sim.mjcf import write_model
from jf_sim.motors import torque
from jf_sim.pose import LEVEL, about, times, turned, whole
from jf_sim.robot import read_robot
from jf_sim.scenarios import Moment

ROBOT = read_robot(design())
POSES = [
    {},
    {"left-hip": 0.5, "right-hip": 0.5, "left-knee": -1.0, "right-knee": -1.0},
    {"left-hip": -0.6, "left-knee": 1.1, "right-hip": 0.3, "right-axle": 2.0},
]


def read(model: str) -> Element:
    return fromstring(model)  # noqa: S314 - our own text


def numbers(element: Element, name: str) -> tuple[float, ...]:
    return tuple(map(float, element.get(name).split()))


def weigh(body: Element, angles: dict, turn=LEVEL, origin=(0, 0, 0)) -> list[tuple]:
    """Mass, centre and turned inertia of each body of the written model, read as MuJoCo's manual says."""
    origin = tuple(a + b for a, b in zip(origin, turned(turn, numbers(body, "pos")), strict=True))
    joint = body.find("joint")
    if joint is not None:
        turn = times(turn, about(numbers(joint, "axis"), angles.get(joint.get("name"), 0)))
    own = body.find("inertial")
    xx, yy, zz, xy, xz, yz = numbers(own, "fullinertia")
    inertia = times(times(turn, ((xx, xy, xz), (xy, yy, yz), (xz, yz, zz))), tuple(zip(*turn, strict=True)))
    centre = tuple(a + b for a, b in zip(origin, turned(turn, numbers(own, "pos")), strict=True))
    found = [(numbers(own, "mass")[0], centre, inertia)]
    for below in body.findall("body"):
        found += weigh(below, angles, turn, origin)
    return found


@pytest.mark.parametrize("angles", POSES)
def test_the_written_model_weighs_what_the_design_weighs(angles):
    parts = weigh(read(write_model(ROBOT, worlds.flat())).find("worldbody/body"), angles)
    expected = whole(ROBOT, angles)
    mass = sum(part[0] for part in parts)
    centre = [sum(part[0] * part[1][i] for part in parts) / mass for i in range(3)]
    assert mass == pytest.approx(expected.mass_kg)
    assert centre == pytest.approx(expected.centre_m)
    for i in range(3):
        moment = sum(
            p[2][i][i] + p[0] * (math.dist(p[1], centre) ** 2 - (p[1][i] - centre[i]) ** 2) for p in parts
        )
        assert moment == pytest.approx(expected.inertia_kg_m2[i][i])


def test_a_pose_moves_the_weight():
    assert whole(ROBOT, {"left-hip": 0.5, "right-hip": 0.5}).centre_m != pytest.approx(
        whole(ROBOT, {}).centre_m
    )
    with pytest.raises(ValueError, match="no joint tail"):
        whole(ROBOT, {"tail": 1})


def test_the_model_holds_every_joint_motor_and_sensor_with_its_limits():
    model = read(write_model(ROBOT, worlds.flat()))
    motors = {motor.get("joint"): motor for motor in model.findall("actuator/motor")}
    for joint in ROBOT.joints:
        written = next(element for element in model.iter("joint") if element.get("name") == joint.id)
        assert written.get("limited") == ("false" if joint.angle_rad is None else None)
        if joint.angle_rad:
            assert numbers(written, "range") == joint.angle_rad
        assert numbers(motors[joint.id], "forcerange") == (-joint.torque_nm, joint.torque_nm)
    assert {site.get("name") for site in model.iter("site")} == {"imu", "left-eye", "right-eye"}
    assert len(model.findall("sensor/rangefinder")) == 2


def test_a_motor_gives_no_more_than_it_has():
    axle = next(joint for joint in ROBOT.joints if joint.id == "left-axle")
    most, fastest = axle.torque_nm, axle.speed_rad_s
    assert torque(axle, 9, 0) == most
    assert torque(axle, -9, 0) == -most
    assert torque(axle, most / 4, 0) == most / 4
    assert torque(axle, 9, fastest / 2) == pytest.approx(most / 2)
    assert torque(axle, 9, fastest) == 0
    assert torque(axle, 9, 2 * fastest) == 0
    # Braking.
    assert torque(axle, -9, fastest) == -most
    assert torque(axle, 9, -fastest) == most


def surface(block: worlds.Block, x: float) -> float:
    """The height of the upper face of a block at x."""
    normal = turned(about((0, 1, 0), block.tilt_rad), (0, 0, 1))
    top = [block.centre_m[i] + normal[i] * block.size_m[2] / 2 for i in range(3)]
    return top[2] - normal[0] / normal[2] * (x - top[0])


def test_a_ramp_starts_on_the_floor_and_ends_at_its_platform():
    slope, platform = worlds.ramp(slope_rad=math.radians(10), length_m=1, start_m=0.5).blocks
    end = 0.5 + math.cos(math.radians(10))
    assert surface(slope, 0.5) == pytest.approx(0)
    assert surface(slope, end) == pytest.approx(math.sin(math.radians(10)))
    assert surface(platform, end) == pytest.approx(surface(slope, end))


def test_only_one_wheel_meets_the_bump():
    wheels = {part.id: part for part in ROBOT.parts if part.id.endswith("wheel")}
    (step,) = worlds.bump(WHEEL_RADIUS / 4, wheels["left-wheel"].centre_m[1]).blocks
    reach = (step.centre_m[1] - step.size_m[1] / 2, step.centre_m[1] + step.size_m[1] / 2)
    assert reach[0] < wheels["left-wheel"].centre_m[1] < reach[1]
    assert not reach[0] < wheels["right-wheel"].centre_m[1] < reach[1]


@pytest.mark.parametrize(
    "world",
    [worlds.flat(), worlds.ramp(), worlds.obstacles(), worlds.bump(0.01, 0.06)],
    ids=lambda world: world.name,
)
def test_the_model_holds_every_block_of_its_world(world):
    model = read(write_model(ROBOT, world))
    names = [geom.get("name") for geom in model.findall("worldbody/geom")]
    assert names == ["floor", *(block.id for block in world.blocks)]


@pytest.mark.parametrize(
    "wrong",
    [
        lambda: worlds.flat(friction=0),
        lambda: worlds.flat(light=2),
        lambda: worlds.ramp(slope_rad=0),
        lambda: worlds.ramp(width_m=0),
        lambda: worlds.bump(0.01, 0),
    ],
)
def test_a_world_that_cannot_be_is_refused(wrong):
    with pytest.raises(ValueError):
        wrong()


def test_the_runs_differ_and_the_same_seed_gives_them_again():
    runs = scenarios.variations(7)
    assert runs == scenarios.variations(7) != scenarios.variations(8)
    assert len({run.seed for run in runs}) == len(runs) == 20
    assert all(0.9 <= run.mass <= 1.1 for run in runs)


def track(seconds: float, place=lambda t: (0, 0), tilt=0.05, height=lambda t: 0.17) -> list[Moment]:
    return [Moment(t / 10, *place(t / 10), height(t / 10), tilt) for t in range(int(seconds * 10) + 1)]


def square(speed: float):
    def place(t: float) -> tuple[float, float]:
        side, along = divmod(t * speed, 2)
        return [(along, 0), (2, along), (2 - along, 2), (0, 2 - along), (0, 0)][min(int(side), 4)]

    return place


def test_a_good_run_passes_and_a_fallen_or_idle_one_does_not():
    assert scenarios.balance(track(30)) is None
    assert "ended after 12.0 s" in scenarios.balance(track(12))
    assert "tilted by 23 degrees" in scenarios.balance(track(30, tilt=0.4))
    assert "drifted 0.3" in scenarios.balance(track(30, lambda t: (t / 50, 0)))
    assert scenarios.balance([]) is not None

    assert scenarios.route(track(59, square(0.2))) is None
    assert "(0, 0)" in scenarios.route(track(100, square(0.12)))
    assert "(2, 0)" in scenarios.route(track(59))
    assert "fell" in scenarios.route(track(59, square(0.2), tilt=1.2))

    climbed = track(20, lambda t: (t / 10, 0), height=lambda t: 0.17 + 0.0087 * t)
    assert scenarios.ramp(climbed, 1.5, 0.17 * 0.75) is None
    beside = [replace(moment, height_m=0.17) for moment in climbed]
    assert scenarios.ramp(beside, 1.5, 0.17) == "It did not reach the top."
    assert "fell" in scenarios.ramp(track(20, tilt=1.2), 1.5, 0.17)
