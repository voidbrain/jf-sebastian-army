"""An invented two-wheeler with legs, to work with until Blueprints holds the real design (F-002-T03).

Its sizes, masses and limits are guesses of the right order, and its parts are solid blocks. Nothing measured
on it says anything about a robot that will be built.
"""

import math

WHEEL_RADIUS = 0.04
LEG = 0.08
FOLD = math.radians(45)
HIP_Z = WHEEL_RADIUS + 2 * LEG * math.cos(FOLD)
SIDEWAYS = [0, 1, 0]
# What every report about this robot says of itself, before any result.
MEANING = (
    "Simulated, with invented sizes, masses, motors and sensors."
    " It says nothing about a robot that will be built."
)
# Three heights with the wheels below the hips; the middle one is the pose as drawn.
POSES = {
    name: {
        f"{side}-{joint}": angle
        for side in ("left", "right")
        for joint, angle in (("hip", hip), ("knee", -2 * hip))
    }
    for name, hip in (("low", 0.35), ("middle", 0.0), ("high", -0.35))
}


def _box(name: str, mass: float, centre: list[float], size: list[float], tilt: float = 0) -> dict:
    x, y, z = size
    along_x, about_y, along_z = (mass / 12 * (a * a + b * b) for a, b in ((y, z), (x, z), (x, y)))
    # Turned about y: the block's own moments mix between x and z.
    cos, sin = math.cos(tilt), math.sin(tilt)
    xx = along_x * cos * cos + along_z * sin * sin
    zz = along_x * sin * sin + along_z * cos * cos
    return {
        "id": name,
        "massKg": mass,
        "centreM": centre,
        "inertiaKgM2": [xx, about_y, zz, 0, (along_z - along_x) * sin * cos, 0],
        "shape": {"kind": "box", "sizeM": size, "tiltRad": tilt},
    }


def _wheel(name: str, mass: float, centre: list[float], width: float) -> dict:
    across = mass / 12 * (3 * WHEEL_RADIUS**2 + width**2)
    return {
        "id": name,
        "massKg": mass,
        "centreM": centre,
        "inertiaKgM2": [across, mass / 2 * WHEEL_RADIUS**2, across, 0, 0, 0],
        "shape": {"kind": "wheel", "radiusM": WHEEL_RADIUS, "widthM": width},
    }


def _leg(side: str, y: float) -> tuple[list[dict], list[dict]]:
    """One leg, `y` to the left of the middle: the knee points back, the wheel stands below the hip."""
    upper, lower, wheel = f"{side}-upper-leg", f"{side}-lower-leg", f"{side}-wheel"
    back, down = LEG * math.sin(FOLD), LEG * math.cos(FOLD)
    outside = y * 1.3  # Clear of the upper leg, which the wheel passes when the robot crouches.
    parts = [
        _box(upper, 0.03, [-back / 2, y, HIP_Z - down / 2], [0.012, 0.008, LEG], FOLD),
        _box(lower, 0.03, [-back / 2, y, WHEEL_RADIUS + down / 2], [0.012, 0.008, LEG], -FOLD),
        _wheel(wheel, 0.05, [0, outside, WHEEL_RADIUS], 0.02),
    ]
    servo = {"axis": SIDEWAYS, "motor": "servo", "speedRadS": 6, "torqueNm": 1.0}
    joints = [
        {
            "id": f"{side}-hip",
            "parent": "body",
            "child": upper,
            "positionM": [0, y, HIP_Z],
            "angleRad": [-0.7, 0.7],
            **servo,
        },
        {
            "id": f"{side}-knee",
            "parent": upper,
            "child": lower,
            "positionM": [-back, y, HIP_Z - down],
            "angleRad": [-1.2, 1.2],
            **servo,
        },
        {
            "id": f"{side}-axle",
            "parent": lower,
            "child": wheel,
            "positionM": [0, outside, WHEEL_RADIUS],
            "axis": SIDEWAYS,
            "motor": "wheel-motor",
            "angleRad": "free",
            "speedRadS": 40,
            "torqueNm": 0.15,
        },
    ]
    return parts, joints


def design() -> dict:
    """The whole robot, as Blueprints would give it."""
    left_parts, left_joints = _leg("left", 0.052)
    right_parts, right_joints = _leg("right", -0.052)
    body_z = HIP_Z + 0.02
    eye = {"kind": "distance", "part": "body"}
    return {
        "name": "invented-balancer",
        "parts": [_box("body", 0.45, [0, 0, body_z], [0.06, 0.09, 0.09]), *left_parts, *right_parts],
        "joints": [*left_joints, *right_joints],
        "sensors": [
            {
                "id": "imu",
                "kind": "inertial",
                "part": "body",
                "positionM": [0, 0, HIP_Z],
                "direction": [1, 0, 0],
            },
            {"id": "left-eye", "positionM": [0.03, 0.03, body_z], "direction": [1, 0.3, 0], **eye},
            {"id": "right-eye", "positionM": [0.03, -0.03, body_z], "direction": [1, -0.3, 0], **eye},
        ],
    }
