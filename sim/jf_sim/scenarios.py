"""The scenarios of phase 1: how each run differs a little from the others, and when a run has passed.

A judge reads the track of a run: what the simulator knows, at even steps of time. A controller never sees it.
The numbers are those of docs/work/records/F-003.md, to confirm once the real sizes are known.
"""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

RUNS = 20
FALLEN_RAD = math.radians(60)


@dataclass(frozen=True)
class Moment:
    time_s: float
    x_m: float
    y_m: float
    height_m: float
    tilt_rad: float


@dataclass(frozen=True)
class Variation:
    """What one run changes: factors on the mass, the friction and the noise of the sensors."""

    seed: int
    mass: float
    friction: float
    noise: float


def variations(seed: int, runs: int = RUNS) -> list[Variation]:
    """The same seed gives the same runs, on every computer."""
    chance = random.Random(seed)  # noqa: S311 - chance that can be repeated, not a secret
    return [
        Variation(
            chance.randrange(2**32),
            chance.uniform(0.9, 1.1),
            chance.uniform(0.75, 1.25),
            chance.uniform(0.5, 1.5),
        )
        for _ in range(runs)
    ]


Track = list[Moment]
Judge = Callable[[Track], str | None]


def balance(track: Track) -> str | None:
    """30 s upright: tilt under 20 degrees once the 5 it starts with are caught, drift under 0.3 m."""
    return _lasted(track, 30) or _tilted(track, 20) or _drifted(track, 0.3)


def route(track: Track) -> str | None:
    """A square of 2 m, each corner within 0.15 m and in order, in under 60 s."""
    left = [(2, 0), (2, 2), (0, 2), (0, 0)]
    for moment in track:
        if moment.tilt_rad >= FALLEN_RAD:
            return f"It fell after {moment.time_s:.1f} s."
        if moment.time_s >= 60:
            break
        if math.dist((moment.x_m, moment.y_m), left[0]) <= 0.15:
            left.pop(0)
            if not left:
                return None
    return f"It did not reach the corner {left[0]} in 60 s."


def ramp(track: Track, end_x_m: float, rise_m: float) -> str | None:
    """Up the slope and onto the platform behind it."""
    start = track[0].height_m if track else 0
    for moment in track:
        if moment.tilt_rad >= FALLEN_RAD:
            return f"It fell after {moment.time_s:.1f} s."
        # Past the end is not enough: beside the ramp it would be past it too.
        if moment.x_m >= end_x_m and moment.height_m - start >= 0.8 * rise_m:
            return None
    return "It did not reach the top."


def _lasted(track: Track, seconds: float) -> str | None:
    lasted = track[-1].time_s if track else 0
    return None if lasted >= seconds else f"It ended after {lasted:.1f} s of {seconds} s."


def _tilted(track: Track, degrees: float) -> str | None:
    for moment in track:
        if not moment.tilt_rad < math.radians(degrees):
            return f"It tilted by {math.degrees(moment.tilt_rad):.0f} degrees after {moment.time_s:.1f} s."
    return None


def _drifted(track: Track, metres: float) -> str | None:
    for moment in track:
        away = math.dist((moment.x_m, moment.y_m), (track[0].x_m, track[0].y_m))
        if not away < metres:
            return f"It drifted {away:.2f} m after {moment.time_s:.1f} s."
    return None
