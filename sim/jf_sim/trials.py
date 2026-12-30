"""The check of phase 1: each scenario twenty times, with its controller and with lesser ones.

`python -m jf_sim.trials <folder>` writes one report for each, and three films.
"""

import json
import sys
from pathlib import Path

from .film import write_film
from .physics import Camera
from .runner import SCENARIOS, Run
from .scenarios import RUNS

DRIVEN = [name for name, asked in SCENARIOS.items() if asked.controllers != ("idle",)]
FRAMES_PER_S = 10


def trial(scenario: str, controller: str, seed: int, runs: int) -> dict:
    """Runs with as many seeds; each can be run again alone, by its seed."""
    found = []
    for number in range(seed, seed + runs):
        run = Run(scenario, controller, number, SCENARIOS[scenario].seconds)
        for _ in run.steps():
            pass
        found.append({"seed": number, "passed": run.why is None, "why": run.why, "measures": run.measures})
    return {
        "meaning": run.meaning,
        "provesLittle": run.scenario.proves_little.get(controller),
        "bot": run.robot.name,
        "scenario": scenario,
        "controller": controller,
        "versions": run.versions,
        "passed": all(run["passed"] for run in found),
        "runs": found,
    }


def write(folder: Path, seed: int, runs: int = RUNS) -> bool:
    """True when the controller of each scenario passes every run, and every lesser one passes none."""
    right = True
    for scenario in DRIVEN:
        controllers = SCENARIOS[scenario].controllers
        for controller in controllers:
            found = trial(scenario, controller, seed, runs)
            passed = sum(run["passed"] for run in found["runs"])
            right = right and passed == (runs if controller == controllers[0] else 0)
            text = json.dumps(found, indent=2, allow_nan=False)
            (folder / f"{scenario}-{controller}.json").write_text(text + "\n", "utf-8")
            print(f"{scenario} with {controller}: {passed} of {runs} passed.")
    return right


def film(file: Path, scenario: str, seed: int) -> None:
    run = Run(scenario, SCENARIOS[scenario].controllers[0], seed, SCENARIOS[scenario].seconds)
    camera = Camera(run.simulation)
    every = round(1 / FRAMES_PER_S / run.simulation.model.opt.timestep)
    frames = (camera.frame() for step in run.steps() if step % every == 0)
    write_film(file, frames, camera.width, camera.height, FRAMES_PER_S)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Say where the reports go: python -m jf_sim.trials <folder>")
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    good = write(target, seed=1)
    for name in ("ramp", "crouch-driving", "bump"):
        film(target / f"{name}.png", name, seed=1)
    sys.exit(0 if good else 1)
