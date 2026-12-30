"""The robot in MuJoCo: it loads, weighs what the design weighs, and keeps its limits."""

import itertools
import math
import random
from copy import deepcopy

import mujoco
import pytest

from jf_sim import worlds
from jf_sim.invented import design
from jf_sim.physics import Simulation
from jf_sim.pose import whole
from jf_sim.robot import Robot, read_robot
from jf_sim.scenarios import variations

ROBOT = read_robot(design())
JOINTS = {joint.id: joint for joint in ROBOT.joints}
LEGS = [part.id for part in ROBOT.parts[1:]]


def in_the_air(robot: Robot = ROBOT) -> Simulation:
    """Without weight and far from the floor: only the motors move it."""
    simulation = Simulation(robot, worlds.flat())
    simulation.model.opt.gravity[:] = 0
    simulation.data.qpos[2] = 5
    return simulation


def stand(simulation: Simulation, angles: dict[str, float]) -> None:
    for name, angle in angles.items():
        simulation.data.joint(name).qpos[0] = angle
    mujoco.mj_forward(simulation.model, simulation.data)


def test_it_loads_and_steps_for_ten_seconds_without_a_warning():
    simulation = Simulation(ROBOT, worlds.flat())
    while simulation.time_s < 10:
        simulation.step({})
    assert simulation.warnings == 0


def test_with_its_motors_off_it_falls_over():
    # What it does today, so that nobody reads "it loads" as "it stands".
    simulation = Simulation(ROBOT, worlds.flat())
    while simulation.time_s < 1:
        simulation.step({})
    assert simulation.tilt_rad > math.radians(80)


@pytest.mark.parametrize("seed", range(20))
def test_no_fall_drives_one_thing_into_another(seed):
    variation = variations(seed, 1)[0]
    simulation = Simulation(ROBOT, worlds.flat(0.8 * variation.friction), variation)
    while simulation.time_s < 3:
        simulation.step({})
        assert simulation.deepest_m < 0.004


@pytest.mark.parametrize(
    "angles",
    [
        {},
        {"left-hip": 0.5, "right-hip": 0.5, "left-knee": -1.0, "right-knee": -1.0},
        {"left-hip": -0.6, "left-knee": 1.1, "right-hip": 0.3, "right-axle": 2.0},
    ],
)
def test_it_weighs_what_the_design_weighs_in_every_pose(angles):
    simulation = Simulation(ROBOT, worlds.flat())
    stand(simulation, angles)
    model, data = simulation.model, simulation.data
    expected = whole(ROBOT, angles)
    assert model.body_subtreemass[1] == pytest.approx(expected.mass_kg, rel=0.01)
    assert list(data.subtree_com[1]) == pytest.approx(expected.centre_m, abs=1e-6)
    total = [[0.0] * 3 for _ in range(3)]
    for body in range(1, model.nbody):
        turn = data.ximat[body].reshape(3, 3)
        away = data.xipos[body] - data.subtree_com[1]
        for i, j in itertools.product(range(3), repeat=2):
            own = sum(turn[i][k] * model.body_inertia[body][k] * turn[j][k] for k in range(3))
            shift = (away @ away if i == j else 0) - away[i] * away[j]
            total[i][j] += own + model.body_mass[body] * shift
    largest = max(expected.inertia_kg_m2[i][i] for i in range(3))
    for i, j in itertools.product(range(3), repeat=2):
        assert total[i][j] == pytest.approx(expected.inertia_kg_m2[i][j], abs=0.01 * largest)


@pytest.mark.parametrize("name", JOINTS)
@pytest.mark.parametrize("way", [1, -1])
def test_a_joint_driven_with_all_it_has_keeps_its_limits(name, way):
    joint = JOINTS[name]
    simulation = in_the_air()
    fastest = strongest = furthest = 0.0
    while simulation.time_s < 3:
        simulation.step({name: way})
        fastest = max(fastest, abs(simulation.speed(name)))
        strongest = max(strongest, abs(simulation.data.actuator(name).force[0]))
        furthest = max(furthest, way * simulation.angle(name))
    assert strongest <= joint.torque_nm
    assert fastest <= 1.01 * joint.speed_rad_s
    if joint.angle_rad is None:
        assert fastest > 0.95 * joint.speed_rad_s
        assert furthest > 10 * math.pi
    else:
        stop = max(way * angle for angle in joint.angle_rad)
        assert stop - math.radians(1) < furthest < stop + math.radians(1)


@pytest.mark.parametrize("ways", list(itertools.product([1, -1], repeat=3)))
@pytest.mark.parametrize("mirror", [1, -1])
def test_all_joints_at_once_keep_their_stops(ways, mirror):
    drive = dict(zip(JOINTS, [*ways, *(mirror * way for way in ways)], strict=True))
    simulation = in_the_air()
    while simulation.time_s < 2:
        simulation.step(drive)
        for joint in ROBOT.joints:
            if joint.angle_rad:
                low, high = joint.angle_rad
                assert low - math.radians(1) < simulation.angle(joint.id) < high + math.radians(1)
            # The blow of a joint that hits its stop turns another faster than its motor can, for a moment.
            assert abs(simulation.speed(joint.id)) < 1.3 * joint.speed_rad_s
    assert simulation.warnings == 0


def closest(robot: Robot) -> float:
    """The least gap between the body and any part of a leg, over the poses the joints allow."""
    simulation = Simulation(robot, worlds.flat())
    gap = 1.0
    hip, knee = (JOINTS[f"left-{name}"].angle_rad for name in ("hip", "knee"))
    for i, j in itertools.product(range(13), repeat=2):
        angles = [low + (high - low) * n / 12 for (low, high), n in ((hip, i), (knee, j))]
        stand(
            simulation,
            {
                f"{side}-{n}": a
                for side in ("left", "right")
                for n, a in zip(("hip", "knee"), angles, strict=True)
            },
        )
        for leg in LEGS:
            body = simulation.model.geom(ROBOT.root.id).id
            other = simulation.model.geom(leg).id
            gap = min(gap, mujoco.mj_geomDistance(simulation.model, simulation.data, body, other, 1.0, None))
    return gap


def test_no_leg_passes_through_the_body_in_any_pose():
    assert closest(ROBOT) > 0.002
    # One that would, to show that this test sees it.
    wrong = deepcopy(design())
    for part in wrong["parts"]:
        if part["id"] == "left-lower-leg":
            part["centreM"][1] -= 0.02
    assert closest(read_robot(wrong)) < 0


def test_a_motor_without_its_tuned_values_is_refused_by_name():
    other = deepcopy(design())
    other["joints"][0]["motor"] = "steam-engine"
    with pytest.raises(
        ValueError, match="The joint left-hip has the motor steam-engine, and nothing is known of it."
    ):
        Simulation(read_robot(other), worlds.flat())


def test_each_part_varies_for_itself_and_the_weight_moves():
    drawn = Simulation(ROBOT, worlds.flat())
    shifts = []
    for variation in variations(1, 20):
        robot = Simulation(ROBOT, worlds.flat(), variation)
        factors = robot.model.body_mass[1:] / drawn.model.body_mass[1:]
        assert len({round(float(factor), 6) for factor in factors}) == len(ROBOT.parts)
        assert all(0.8 < factor < 1.22 for factor in factors)
        shifts.append(robot.data.subtree_com[1] - drawn.data.subtree_com[1])
        # The shapes stay: only the weight inside them moves.
        assert robot.model.geom("body").pos == pytest.approx(drawn.model.geom("body").pos)
    for axis in range(3):
        moved = [float(shift[axis]) for shift in shifts]
        assert min(moved) < -0.002
        assert max(moved) > 0.002


def test_no_motor_holds_a_joint_against_every_blow():
    # Known and written down in F-002: driven at random, a joint is pushed beyond what its motor can brake.
    simulation = in_the_air()
    chance = random.Random(0)  # noqa: S311 - a repeatable run, not a secret
    fastest = 0.0
    for step in range(5000):
        if step % 100 == 0:
            drive = {name: chance.choice((-1, 1)) for name in JOINTS}
        simulation.step(drive)
        fastest = max(fastest, *(abs(simulation.speed(n)) / joint.speed_rad_s for n, joint in JOINTS.items()))
    assert 1.05 < fastest < 1.5


def test_a_judge_sees_where_the_body_is_not_where_its_weight_is():
    drawn = Simulation(ROBOT, worlds.flat()).moment
    for variation in variations(1, 20):
        moment = Simulation(ROBOT, worlds.flat(), variation).moment
        assert (moment.x_m, moment.y_m, moment.height_m) == pytest.approx(
            (drawn.x_m, drawn.y_m, drawn.height_m)
        )
