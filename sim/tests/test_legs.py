"""The controller of stage 2: legs that stand up, crouch and keep the body level."""

import math
from dataclasses import replace

import pytest

from jf_sim import trials
from jf_sim.invented import design
from jf_sim.legs import Legs
from jf_sim.robot import read_robot
from jf_sim.runner import Run
from jf_sim.scenarios import Moment, bump, crouch, stand_up

ROBOT = read_robot(design())
JOINTS = {joint.id: joint for joint in ROBOT.joints}
STAGE_2 = {"stand-up": 6, "crouch": 20, "crouch-driving": 20, "bump": 12}


@pytest.mark.parametrize("scenario", STAGE_2)
def test_all_twenty_varied_runs_pass_and_none_without_legs_that_move(scenario, seeds):
    found = trials.trial(scenario, "stage-2", seed=1, runs=seeds)
    assert [run["why"] for run in found["runs"] if not run["passed"]] == []
    for less in ("stage-1", "idle"):
        found = trials.trial(scenario, less, seed=1, runs=seeds)
        assert [run["passed"] for run in found["runs"]] == [False] * seeds


@pytest.mark.parametrize("scenario", STAGE_2)
def test_no_joint_is_asked_for_more_than_it_has(scenario):
    run = Run(scenario, "stage-2", 3, STAGE_2[scenario])
    for _ in run.steps():
        for name, angle in run.controller.pose.items():
            low, high = JOINTS[name].angle_rad
            assert low < angle < high
        for name, joint in JOINTS.items():
            assert abs(run.simulation.speed(name)) < joint.speed_rad_s
            if joint.angle_rad:
                low, high = joint.angle_rad
                assert low < run.simulation.angle(name) < high
                # Never at its limit of force: what a leg is asked for, it can give.
                assert abs(run.simulation.data.actuator(name).force[0]) < 0.9 * joint.torque_nm


def test_it_is_the_legs_that_bring_the_body_level():
    run = Run("bump", "stage-2", 1, 12)
    run.controller.levels = False
    for _ in run.steps():
        pass
    assert math.degrees(abs(run.track[-1].roll_rad)) > 3
    assert run.why.startswith("It leaned sideways by ")


def test_a_leg_of_other_lengths_is_refused():
    other = design()
    for joint in other["joints"]:
        if joint["id"].endswith("knee"):
            joint["positionM"][2] += 0.02
    with pytest.raises(ValueError, match="left-knee is not in the middle of its leg"):
        Legs(read_robot(other), [(0, 0.1)])


def track(*moments: tuple[float, float, float, float, float]) -> list[Moment]:
    """Time, x, height, tilt and roll in degrees."""
    return [Moment(t, x, 0, z, math.radians(tilt), math.radians(roll)) for t, x, z, tilt, roll in moments]


def test_the_judge_of_standing_up():
    assert stand_up(track((0, 0, 0.09, 0, 0), (2.9, 0, 0.17, 0, 0), (6, 0, 0.17, 0, 0)), 0.16) is None
    late = track((0, 0, 0.09, 0, 0), (3.1, 0, 0.17, 0, 0), (6, 0, 0.17, 0, 0))
    assert stand_up(late, 0.16) == "It was not up after 3 s."
    fell = track((0, 0, 0.09, 0, 0), (2, 0, 0.17, 0, 0), (4, 0, 0.1, 61, 0))
    assert stand_up(fell, 0.16) == "It fell after 4.0 s."
    sank = track((0, 0, 0.09, 0, 0), (2, 0, 0.17, 0, 0), (6, 0, 0.1, 0, 0))
    assert stand_up(sank, 0.16) == "It did not stay up."


def test_the_judge_of_crouching():
    turns = [(t, 0, z, 5, 0) for t, z in enumerate((0.17, 0.09, 0.2, 0.09, 0.2, 0.09, 0.2))]
    assert crouch(track(*turns), 0.1, 0.19, 0.3) is None
    assert crouch(track(*turns[:5]), 0.1, 0.19, 0.3) == "It went down and up 2 times, not 3."
    assert crouch(track(*turns, (9, 0.4, 0.2, 5, 0)), 0.1, 0.19, 0.3).startswith("It drifted")
    assert crouch(track(*turns, (9, 0.4, 0.2, 5, 0)), 0.1, 0.19, None) is None
    assert crouch(track(*turns, (9, 0, 0.2, 21, 0)), 0.1, 0.19, 0.3).startswith("It tilted")


def test_the_judge_of_the_bump():
    good = [(0, 0, 0.17, 0, 0), (2, 0.6, 0.17, 0, 4), (4.1, 1, 0.17, 0, 0.5), (12, 1.4, 0.17, 0, 0)]
    assert bump(track(*good), 0.5) is None
    assert bump(track(*good[:1]), 0.5) == "It did not reach the bump."
    assert bump(track(*good, (13, 1.4, 0.17, 0, 3)), 0.5) == "It leaned sideways by 3.0 degrees after 13.0 s."
    assert bump(track(*good[:2]), 0.5) == "It ended before 2 s on the bump."


def test_a_robot_that_was_pushed_beside_the_bump_has_not_passed_it():
    good = track((0, 0, 0.17, 0, 0), (2, 0.6, 0.17, 0, 4), (4.1, 1, 0.17, 0, 0), (12, 1.4, 0.17, 0, 0))
    assert bump([*good[:3], replace(good[3], y_m=-0.1)], 0.5) == "It was beside the bump after 12.0 s."
