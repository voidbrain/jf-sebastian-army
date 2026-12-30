"""One run of a scenario: the robot, its world, its controller and its judge, and the report of it."""

import json
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import jf_sim.scenarios as judges

from .balance import Balance
from .invented import POSES, design
from .mjcf import STEP_S, write_model
from .physics import SIMULATOR, Simulation, varied
from .robot import Robot, read_robot
from .sensors import Readings
from .worlds import World, flat, ramp

HERE = Path(__file__).parent
FRICTION = 0.8
# Deeper than this, something has passed into something: the numbers of the run mean nothing.
SOUND_M = 0.005
SLOPE_RAD, SLOPE_M, SLOPE_AT_M = math.radians(10), 1.0, 0.5
TOP_X_M, TOP_Z_M = SLOPE_AT_M + SLOPE_M * math.cos(SLOPE_RAD), SLOPE_M * math.sin(SLOPE_RAD)


@dataclass(frozen=True)
class Scenario:
    seconds: float
    judge: judges.Judge
    controller: str = "stage-1"
    # Half the runs start tilted forwards by this much, half backwards.
    tilt_rad: float = 0.0
    points: tuple[tuple[float, float], ...] = ()
    world: Callable[[float], World] = flat
    ends_with_a_fall: bool = True


SCENARIOS = {
    # Let go with its motors off. A pass says that the model is sound, not that the robot can stand.
    "motors-off": Scenario(2, lambda track: None, controller="idle", ends_with_a_fall=False),
    "balance": Scenario(30, judges.balance, tilt_rad=math.radians(5)),
    "route": Scenario(60, judges.route, points=((2, 0), (2, 2), (0, 2), (0, 0))),
    "ramp": Scenario(
        20,
        lambda track: judges.ramp(track, TOP_X_M, TOP_Z_M),
        points=((TOP_X_M + 0.5, 0),),
        world=lambda friction: ramp(SLOPE_RAD, SLOPE_M, start_m=SLOPE_AT_M, friction=friction),
    ),
}


class Idle:
    """Does nothing: what passes with it proves nothing about a controller."""

    def drive(self, now: Readings) -> dict[str, float]:
        return {}


CONTROLLERS: dict[str, Callable[[Robot, Scenario], Idle | Balance]] = {
    "idle": lambda robot, scenario: Idle(),
    "stage-1": lambda robot, scenario: Balance(robot, POSES["middle"], scenario.points),
}


class Run:
    def __init__(self, scenario: str, controller: str, seed: int, seconds: float):
        if scenario not in SCENARIOS:
            raise ValueError(f"There is no scenario called {scenario}. Use {', '.join(SCENARIOS)}.")
        if controller not in CONTROLLERS:
            raise ValueError(f"There is no controller called {controller}. Use {', '.join(CONTROLLERS)}.")
        self.scenario = SCENARIOS[scenario]
        if self.scenario.controller == "idle" != controller:
            raise ValueError(f"{scenario} runs with idle alone.")
        self.robot = read_robot(design())
        self.seconds = seconds
        self.versions = _versions(self.robot, scenario, controller)
        variation = judges.variations(seed, 1)[0]
        world = self.scenario.world(FRICTION * variation.friction)
        self.simulation = Simulation(varied(self.robot, variation), world, variation)
        self.simulation.place(POSES["middle"], self.scenario.tilt_rad * (1 if seed % 2 else -1))
        # It knows the robot as it is drawn, not how this one differs.
        self.controller = CONTROLLERS[controller](self.robot, self.scenario)
        self.track = [self.simulation.moment]
        self.deepest_m = 0.0

    def steps(self) -> Iterator[int]:
        """Run it, one step of time after another."""
        for step in range(1, max(1, round(self.seconds / STEP_S)) + 1):
            self.simulation.step(self.controller.drive(self.simulation.read()))
            self.track.append(self.simulation.moment)
            self.deepest_m = max(self.deepest_m, self.simulation.deepest_m)
            yield step
            if self.scenario.ends_with_a_fall and self.track[-1].tilt_rad >= judges.FALLEN_RAD:
                return

    @property
    def why(self) -> str | None:
        """Why it has not passed; None when it has."""
        if self.simulation.warnings:
            return "MuJoCo warned: the numbers of this run mean nothing."
        if self.deepest_m >= SOUND_M:
            return f"Something sank {1000 * self.deepest_m:.1f} mm into something else."
        return self.scenario.judge(self.track)

    @property
    def measures(self) -> dict[str, float]:
        first, last = self.track[0], self.track[-1]
        return {
            "simulatedS": last.time_s,
            "warnings": self.simulation.warnings,
            "deepestM": self.deepest_m,
            "worstTiltRad": max(moment.tilt_rad for moment in self.track),
            "furthestM": max(math.dist((m.x_m, m.y_m), (first.x_m, first.y_m)) for m in self.track),
            "finalTiltRad": last.tilt_rad,
            "finalHeightM": last.height_m,
        }


def _hash(*texts: str) -> str:
    return sha256("\0".join(texts).encode()).hexdigest()


def _source(name: str) -> str:
    return (HERE / name).read_text("utf-8")


def _versions(robot: Robot, scenario: str, controller: str) -> dict[str, str]:
    """What ran, by the SHA-256 of what makes it up. `code` is all of it: every file here."""
    asked = SCENARIOS[scenario]
    asks = [scenario, asked.seconds, asked.tilt_rad, asked.points, repr(asked.world(FRICTION))]
    return {
        "model": _hash(write_model(robot, flat())),
        "controller": _hash(controller, "" if controller == "idle" else _source("balance.py")),
        "scenario": _hash(json.dumps(asks), _source("scenarios.py")),
        "code": _hash(*(f"{path.name}\0{_source(path.name)}" for path in sorted(HERE.glob("*.py")))),
        "simulator": SIMULATOR,
    }


def simulate(request: dict, stopping: Callable[[], bool]) -> Iterator[dict]:
    """Yield progress messages and one report; return early, without a report, when asked to stop."""
    name = design()["name"]
    if request["bot"] != name:
        raise ValueError(f"MuJoCo runs no bot called {request['bot']}. Use {name}.")
    scenario = request["scenario"]
    known = SCENARIOS.get(scenario)
    controller = request.get("controller", known.controller if known else "idle")
    run = Run(scenario, controller, request["seed"], request["durationS"])
    if stopping():
        return
    for step in run.steps():
        if stopping():
            return
        if step % round(1 / STEP_S) == 0:
            yield {"type": "progress", "run": request["run"], "simulatedS": step * STEP_S}
    yield {
        "type": "report",
        "run": request["run"],
        # What ran, by its own name.
        "bot": run.robot.name,
        "simulator": "mujoco",
        "scenario": scenario,
        "seed": request["seed"],
        "controller": controller,
        "versions": run.versions,
        "passed": run.why is None,
        **({"why": run.why} if run.why else {}),
        "measures": run.measures,
    }
