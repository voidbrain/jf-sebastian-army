"""One run of a scenario: the robot, its world, its controller and its judge, and the report of it."""

import json
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import jf_sim.scenarios as judges

from .balance import Balance
from .invented import MEANING, WHEEL_RADIUS, design
from .legs import Legs
from .mjcf import STEP_S, write_model
from .physics import SIMULATOR, Simulation
from .robot import Robot, read_robot
from .sensors import Readings
from .worlds import World, bump, flat, ramp

HERE = Path(__file__).parent
FRICTION = 0.8
# Deeper than this, something has passed into something: the numbers of the run mean nothing.
SOUND_M = 0.005
SLOPE_RAD, SLOPE_M, SLOPE_AT_M = math.radians(10), 1.0, 0.5
# Of the hips above the axles: a full crouch, as drawn, and up. The body is 0.06 m higher above the floor.
LOW_M, MIDDLE_M, HIGH_M = 0.045, 0.113, 0.15
TOP_X_M, TOP_Z_M = SLOPE_AT_M + SLOPE_M * math.cos(SLOPE_RAD), SLOPE_M * math.sin(SLOPE_RAD)


@dataclass(frozen=True)
class Scenario:
    seconds: float
    judge: judges.Judge
    # The one that has to pass comes first; every other one has to fail.
    controllers: tuple[str, ...] = ("stage-1", "idle")
    # Half the runs start tilted forwards by this much, half backwards.
    tilt_rad: float = 0.0
    points: tuple[tuple[float, float], ...] = ()
    # From when on the hips are how high.
    heights: tuple[tuple[float, float], ...] = ((0, MIDDLE_M),)
    world: Callable[[float], World] = flat
    ends_with_a_fall: bool = True
    # What a pass means here beyond the robot being invented.
    meaning: str = ""
    # Controllers that could not pass whatever they did well, and why.
    proves_little: dict[str, str] = field(default_factory=dict)


BUMP_AT_M = 0.5
ON_LEGS = ("stage-2", "stage-1", "idle")
HELD = {"stage-1": "Held legs cannot go up or down, so this failure is certain and proves little."}
THREE_TIMES = (
    (0, MIDDLE_M),
    *((at + 5 * turn, height) for turn in range(3) for at, height in ((1, LOW_M), (3.5, HIGH_M))),
)


def _crouch(track: judges.Track, drift_m: float | None) -> str | None:
    return judges.crouch(track, LOW_M + 0.065, HIGH_M + 0.055, drift_m)


def _came(track: judges.Track, x_m: float) -> str | None:
    return None if track[-1].x_m >= x_m else f"It came {track[-1].x_m:.1f} m far, not {x_m} m."


SCENARIOS = {
    "motors-off": Scenario(
        2,
        lambda track: None,
        controllers=("idle",),
        ends_with_a_fall=False,
        meaning=" Its motors are off and it falls: a pass says the model is sound, not that it can stand.",
    ),
    "balance": Scenario(30, judges.balance, tilt_rad=math.radians(5)),
    "route": Scenario(
        60,
        judges.route,
        points=((2, 0), (2, 2), (0, 2), (0, 0)),
        # Tried with five runs each.
        meaning=" It finds its way by its turning sensor alone: if that changes by 0.002 rad/s after the"
        " second in which it is held still, it still arrives; at 0.005 it misses the corners.",
    ),
    "ramp": Scenario(
        20,
        lambda track: judges.ramp(track, TOP_X_M, TOP_Z_M),
        points=((TOP_X_M + 0.5, 0),),
        world=lambda friction: ramp(SLOPE_RAD, SLOPE_M, start_m=SLOPE_AT_M, friction=friction),
    ),
    "stand-up": Scenario(
        6,
        lambda track: judges.stand_up(track, MIDDLE_M + 0.055),
        controllers=ON_LEGS,
        heights=((0, LOW_M), (0.5, MIDDLE_M)),
        proves_little=HELD,
    ),
    "crouch": Scenario(
        20,
        lambda track: _crouch(track, 0.3),
        controllers=ON_LEGS,
        heights=THREE_TIMES,
        proves_little=HELD,
    ),
    "crouch-driving": Scenario(
        20,
        lambda track: _crouch(track, None) or _came(track, 2.8),
        controllers=ON_LEGS,
        heights=THREE_TIMES,
        points=((3, 0),),
        proves_little=HELD,
    ),
    "bump": Scenario(
        12,
        lambda track: judges.bump(track, BUMP_AT_M),
        controllers=ON_LEGS,
        points=((1.5, 0),),
        # A quarter of the wheel high, under the left one, and long enough to stand on.
        world=lambda friction: bump(WHEEL_RADIUS / 4, 0.0676, BUMP_AT_M, length_m=2, friction=friction),
    ),
}


class Idle:
    """Does nothing: what passes with it proves nothing about a controller."""

    def rest(self, still: list[Readings]) -> None:
        pass

    def drive(self, now: Readings) -> dict[str, float]:
        return {}


def _start(robot: Robot, scenario: Scenario) -> dict[str, float]:
    """The pose it starts in; stage 1 keeps it."""
    return Legs(robot, scenario.heights).pose


CONTROLLERS: dict[str, Callable[[Robot, Scenario], Idle | Balance]] = {
    "idle": lambda robot, scenario: Idle(),
    "stage-2": lambda robot, scenario: Legs(robot, scenario.heights, scenario.points),
    "stage-1": lambda robot, scenario: Balance(robot, _start(robot, scenario), scenario.points),
}


SOURCES = {"idle": (), "stage-1": ("balance.py",), "stage-2": ("balance.py", "legs.py")}


class Run:
    def __init__(self, scenario: str, controller: str, seed: int, seconds: float):
        if scenario not in SCENARIOS:
            raise ValueError(f"There is no scenario called {scenario}. Use {', '.join(SCENARIOS)}.")
        if controller not in CONTROLLERS:
            raise ValueError(f"There is no controller called {controller}. Use {', '.join(CONTROLLERS)}.")
        self.scenario = SCENARIOS[scenario]
        if controller not in self.scenario.controllers:
            known = ", ".join(self.scenario.controllers)
            raise ValueError(f"{scenario} does not run with {controller}. Use {known}.")
        self.robot = read_robot(design())
        self.seconds = seconds
        self.versions = _versions(self.robot, scenario, controller)
        variation = judges.variations(seed, 1)[0]
        world = self.scenario.world(FRICTION * variation.friction)
        self.simulation = Simulation(self.robot, world, variation)
        tilt = self.scenario.tilt_rad * (1 if seed % 2 else -1)
        self.simulation.place(_start(self.robot, self.scenario), tilt)
        # It knows the robot as it is drawn, not how this one differs.
        self.controller = CONTROLLERS[controller](self.robot, self.scenario)
        self.controller.rest(self.simulation.hold())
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
    def meaning(self) -> str:
        return MEANING + self.scenario.meaning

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
    asks = [scenario, asked.seconds, asked.tilt_rad, asked.points, asked.heights, repr(asked.world(FRICTION))]
    return {
        "model": _hash(write_model(robot, flat())),
        "controller": _hash(controller, *(_source(name) for name in SOURCES[controller])),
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
    controller = request.get("controller", known.controllers[0] if known else "idle")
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
        "meaning": run.meaning,
        "passed": run.why is None,
        **({"why": run.why} if run.why else {}),
        "measures": run.measures,
    }
