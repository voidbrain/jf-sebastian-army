"""The motors: what a design cannot know about them, and how one is driven.

A motor is modelled as one with brushes behind its gears: with all its voltage it gives its limit of torque
when it stands, less the faster it turns, and none at its greatest speed. Beyond that speed it brakes.
"""

from dataclasses import dataclass

from .robot import Joint


@dataclass(frozen=True)
class Tuned:
    """The inertia of the rotor as the joint feels it: its own, times the square of the gear ratio."""

    rotor_kg_m2: float


# Estimates of the right order, not measured: F-002-T03 gives each its source, with friction and play.
# A rotor of 1e-8 to 1e-7 kg m2 behind gears of 1:100 to 1:300 gives 1e-3; behind 1:30 it gives 1e-4.
TUNED = {"servo": Tuned(1e-3), "wheel-motor": Tuned(1e-4)}


def tuned(joint: Joint) -> Tuned:
    if joint.motor not in TUNED:
        raise ValueError(f"The joint {joint.id} has the motor {joint.motor}, and nothing is known of it.")
    return TUNED[joint.motor]


def drive(joint: Joint, wanted_nm: float, speed_rad_s: float) -> float:
    """The share of the voltage, from -1 to 1, that gives this torque at this speed, or the most there is."""
    share = wanted_nm / joint.torque_nm + speed_rad_s / joint.speed_rad_s
    return max(-1.0, min(1.0, share))
