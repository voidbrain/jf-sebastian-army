"""The scenarios of phase 1: how each run differs a little from the others, and when a run has passed.

A judge reads the track of a run: what the simulator knows, at even steps of time. A controller never sees it.
The numbers are those of docs/work/records/F-003.md, to confirm once the real sizes are known.
"""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

RUNS = 20
# An estimate for a small cheap sensor; F-002-T03 gives it its source.
OFF_RAD_S = 0.02
FALLEN_RAD = math.radians(60)


@dataclass(frozen=True)
class Moment:
    time_s: float
    x_m: float
    y_m: float
    height_m: float
    tilt_rad: float
    # Sideways alone; `tilt_rad` counts it too.
    roll_rad: float = 0.0


@dataclass(frozen=True)
class Variation:
    """What one run changes: factors on the mass, the friction and the noise of the sensors.

    From the seed also comes how each part differs for itself, in physics.py.
    """

    seed: int
    mass: float
    friction: float
    noise: float
    # What the inertial sensor tells of each axis when nothing turns.
    turning_off_rad_s: tuple[float, float, float] = (0.0, 0.0, 0.0)


def variations(seed: int, runs: int = RUNS) -> list[Variation]:
    """The same seed gives the same runs, on every computer."""
    chance = random.Random(seed)  # noqa: S311 - chance that can be repeated, not a secret
    return [
        Variation(
            chance.randrange(2**32),
            chance.uniform(0.9, 1.1),
            chance.uniform(0.75, 1.25),
            chance.uniform(0.5, 1.5),
            tuple(chance.uniform(-OFF_RAD_S, OFF_RAD_S) for _ in range(3)),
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


def stand_up(track: Track, height_m: float) -> str | None:
    """From a crouch to its height within 3 s, and it stays there without a fall."""
    if fallen := _fallen(track):
        return fallen
    up = next((moment.time_s for moment in track if moment.height_m >= height_m), math.inf)
    if up > 3:
        return "It was not up after 3 s."
    if any(moment.height_m < height_m - 0.01 for moment in track if moment.time_s > up):
        return "It did not stay up."
    return None


def crouch(track: Track, low_m: float, high_m: float, drift_m: float | None) -> str | None:
    """Three times down and up: tilt under 20 degrees, and drift under `drift_m` unless it drives."""
    turns, down = 0, False
    for moment in track:
        if not down and moment.height_m <= low_m:
            down = True
        elif down and moment.height_m >= high_m:
            turns, down = turns + 1, False
    if wrong := _tilted(track, 20) or (_drifted(track, drift_m) if drift_m else None):
        return wrong
    return None if turns >= 3 else f"It went down and up {turns} times, not 3."


def bump(track: Track, start_m: float) -> str | None:
    """One wheel on a step: 2 s after it got there the body is level within 1 degree, and stays so."""
    if fallen := _fallen(track):
        return fallen
    there = next((moment.time_s for moment in track if moment.x_m >= start_m), None)
    if there is None:
        return "It did not reach the bump."
    after = [moment for moment in track if moment.time_s >= there + 2]
    if not after:
        return "It ended before 2 s on the bump."
    for moment in after:
        # Further aside, both wheels or none would be on it, and level would mean nothing.
        if abs(moment.y_m) >= 0.06:
            return f"It was beside the bump after {moment.time_s:.1f} s."
        if abs(moment.roll_rad) >= math.radians(1):
            leaned = abs(math.degrees(moment.roll_rad))
            return f"It leaned sideways by {leaned:.1f} degrees after {moment.time_s:.1f} s."
    return None


def _fallen(track: Track) -> str | None:
    for moment in track:
        if moment.tilt_rad >= FALLEN_RAD:
            return f"It fell after {moment.time_s:.1f} s."
    return None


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
