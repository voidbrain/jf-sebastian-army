"""A stand-in simulation: arithmetic that proves the bridge, not physics.

A tilt that starts at 5 degrees and shrinks at a rate the seed chooses. It stays as the bridge's own
test, for it answers at once.
"""

import math
import random
from collections.abc import Callable, Iterator

STEP_S = 0.01
PROGRESS_EVERY = 100


def simulate(request: dict, stopping: Callable[[], bool]) -> Iterator[dict]:
    """Yield progress messages and one report; return early, without a report, when asked to stop."""
    if request["bot"] != "stand-in":
        raise ValueError(f"The stand-in runs no bot called {request['bot']}. Use stand-in.")
    if request["scenario"] != "stand-in":
        raise ValueError(f"There is no scenario called {request['scenario']}. Use stand-in.")
    rate = random.Random(request["seed"]).uniform(0.5, 1.5)  # noqa: S311 - a repeatable run, not a secret
    tilt = math.radians(5)
    steps = max(1, round(request["durationS"] / STEP_S))
    for step in range(1, steps + 1):
        if stopping():
            return
        tilt -= tilt * rate * STEP_S
        if step % PROGRESS_EVERY == 0:
            yield {"type": "progress", "run": request["run"], "simulatedS": step * STEP_S}
    yield {
        "type": "report",
        "run": request["run"],
        # Its own name and not the one it was asked for: a report names what ran.
        "bot": "stand-in",
        "simulator": "stand-in",
        "scenario": request["scenario"],
        "seed": request["seed"],
        "meaning": "Arithmetic, not physics: it says nothing about a robot.",
        "passed": tilt < math.radians(5),
        "measures": {"finalTiltRad": tilt},
    }
