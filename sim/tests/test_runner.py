"""The runs of phase 1: twenty varied ones of each scenario, and a controller that does nothing."""

import json
import re
import struct
import zlib

import pytest

from jf_sim import mjcf, runner, trials
from jf_sim.film import write_film
from jf_sim.runner import SCENARIOS, Run

STAGE_1 = ["balance", "route", "ramp"]
REQUEST = {
    "run": "run-1",
    "bot": "invented-balancer",
    "simulator": "mujoco",
    "scenario": "motors-off",
    "seed": 7,
    "durationS": 3,
}


def report(**changed) -> dict:
    return list(runner.simulate({**REQUEST, **changed}, lambda: False))[-1]


@pytest.mark.parametrize("scenario", STAGE_1)
def test_all_twenty_varied_runs_pass(scenario, seeds):
    found = trials.trial(scenario, "stage-1", seed=1, runs=seeds)
    assert [run["why"] for run in found["runs"] if not run["passed"]] == []
    assert len(found["runs"]) == seeds
    assert found["passed"] is True


@pytest.mark.parametrize("scenario", STAGE_1)
def test_a_controller_that_does_nothing_fails_every_one(scenario, seeds):
    found = trials.trial(scenario, "idle", seed=1, runs=seeds)
    assert [run["passed"] for run in found["runs"]] == [False] * seeds
    assert found["passed"] is False


def test_a_report_names_what_ran_and_can_be_repeated():
    first = report(scenario="balance", durationS=30)
    assert {
        name: first[name] for name in ("bot", "simulator", "scenario", "seed", "controller", "passed")
    } == {
        "bot": "invented-balancer",
        "simulator": "mujoco",
        "scenario": "balance",
        "seed": 7,
        "controller": "stage-1",
        "passed": True,
    }
    assert set(first["versions"]) == {"model", "controller", "scenario", "code", "simulator"}
    assert first["versions"]["simulator"] == "mujoco 4.2.0"
    assert first == report(scenario="balance", durationS=30)
    assert first["measures"] != report(scenario="balance", durationS=30, seed=8)["measures"]


def test_each_hash_follows_what_it_names_and_nothing_else():
    balance, route, idle = (
        Run(scenario, controller, 7, 60).versions
        for scenario, controller in (("balance", "stage-1"), ("route", "stage-1"), ("balance", "idle"))
    )
    assert balance["model"] == route["model"] == idle["model"]
    assert balance["scenario"] == idle["scenario"] != route["scenario"]
    assert balance["controller"] == route["controller"] != idle["controller"]
    assert balance["code"] == route["code"] == idle["code"]


def test_a_failed_run_says_why():
    fallen = report(scenario="balance", durationS=30, controller="idle")
    assert fallen["passed"] is False
    assert fallen["why"].startswith("It ended after ")
    # It ends with the fall: nothing after it is worth the time.
    assert fallen["measures"]["simulatedS"] < 3


def test_motors_off_passes_and_names_no_controller_that_drove():
    found = report()
    assert (found["passed"], found["controller"], found["measures"]["warnings"]) == (True, "idle", 0)


def test_motors_off_fails_when_things_sink_into_the_floor(monkeypatch):
    # The contacts MuJoCo has by default, and this model had at first.
    monkeypatch.setattr(mjcf, "HARD", "0.02 1")
    found = report()
    assert found["passed"] is False
    assert re.fullmatch(r"Something sank \d+\.\d mm into something else\.", found["why"])


def test_motors_off_fails_when_mujoco_warns_and_no_file_is_left_behind(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    run = Run("motors-off", "idle", 7, 0.01)
    run.simulation.data.qvel[0] = 1e12
    for _ in run.steps():
        pass
    assert run.why == "MuJoCo warned: the numbers of this run mean nothing."
    assert "simulation is unstable" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_report_says_itself_that_the_sizes_are_invented(scenario):
    found = report(scenario=scenario, durationS=0.01)
    assert found["meaning"].startswith("Simulated, with invented sizes, masses, motors and sensors.")
    # Read from the top, it comes before any result.
    assert list(found).index("meaning") < list(found).index("passed")
    assert ("not that it can stand" in found["meaning"]) == (scenario == "motors-off")
    assert ("misses the corners" in found["meaning"]) == (scenario == "route")


def test_a_trial_says_which_failure_proves_little():
    held = trials.trial("crouch", "stage-1", seed=1, runs=1)
    assert held["meaning"].startswith("Simulated, with invented sizes")
    assert held["provesLittle"].startswith("Held legs cannot")
    assert trials.trial("bump", "stage-1", seed=1, runs=1)["provesLittle"] is None


def test_what_it_does_not_know_is_refused_by_name():
    for changed, words in (
        ({"bot": "stand-in"}, "MuJoCo runs no bot called stand-in"),
        ({"scenario": "moon"}, "There is no scenario called moon"),
        ({"controller": "pilot"}, "There is no controller called pilot"),
        ({"controller": "stage-1"}, "motors-off does not run with stage-1. Use idle"),
        (
            {"controller": "stage-2", "scenario": "route"},
            "route does not run with stage-2. Use stage-1, idle",
        ),
    ):
        with pytest.raises(ValueError, match=words):
            report(**changed)


def test_a_run_ends_without_a_report_when_it_is_stopped():
    assert list(runner.simulate({**REQUEST, "durationS": 3600}, lambda: True)) == []


def test_every_scenario_puts_the_robot_on_its_wheels():
    for name in SCENARIOS:
        simulation = Run(name, SCENARIOS[name].controllers[0], 1, 60).simulation
        assert 0 < simulation.deepest_m < 1e-6
        assert simulation.warnings == 0


def test_the_trials_write_a_report_of_each_scenario_with_both_controllers(tmp_path, monkeypatch):
    assert trials.write(tmp_path, seed=1, runs=1) is True
    kept = {path.name: json.loads(path.read_text("utf-8")) for path in tmp_path.glob("*.json")}
    assert sorted(kept) == sorted(
        f"{scenario}-{controller}.json"
        for scenario, asked in SCENARIOS.items()
        if asked.controllers != ("idle",)
        for controller in asked.controllers
    )
    assert kept["balance-stage-1.json"]["versions"] == Run("balance", "stage-1", 1, 30).versions
    # Green means both: the controller passes, and doing nothing does not.
    passes = trials.trial
    monkeypatch.setattr(
        trials,
        "trial",
        lambda scenario, _, seed, runs: passes(scenario, SCENARIOS[scenario].controllers[0], seed, runs),
    )
    assert trials.write(tmp_path, seed=1, runs=1) is False


def test_a_film_is_a_picture_that_moves(tmp_path):
    # Two frames of two by one points: red and green, then blue and white.
    frames = [bytes([255, 0, 0, 0, 255, 0]), bytes([0, 0, 255, 255, 255, 255])]
    write_film(tmp_path / "film.png", frames, width=2, height=1, per_second=10)
    data = (tmp_path / "film.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    chunks, at = [], 8
    while at < len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        kind, body = data[at + 4 : at + 8], data[at + 8 : at + 8 + length]
        assert struct.unpack(">I", data[at + 8 + length : at + 12 + length]) == (zlib.crc32(kind + body),)
        chunks.append((kind.decode(), body))
        at += 12 + length
    assert [kind for kind, _ in chunks] == ["IHDR", "acTL", "fcTL", "IDAT", "fcTL", "fdAT", "IEND"]
    assert struct.unpack(">II", chunks[1][1]) == (2, 0)
    assert zlib.decompress(chunks[3][1]) == b"\0" + frames[0]
    assert zlib.decompress(chunks[5][1][4:]) == b"\0" + frames[1]
