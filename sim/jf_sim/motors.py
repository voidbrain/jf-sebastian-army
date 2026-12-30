"""What a motor can give. A simulator lets a joint turn at any speed; a motor does not."""

from .robot import Joint


def torque(joint: Joint, wanted: float, speed: float) -> float:
    """The torque the motor gives when asked for `wanted` at this speed.

    Never more than its limit, and less the faster it already turns that way: none at its greatest speed.
    Against the turning, braking, it gives all it has.
    """
    limit = joint.torque_nm
    ahead = max(0.0, limit * min(1.0, 1 - speed / joint.speed_rad_s))
    back = max(0.0, limit * min(1.0, 1 + speed / joint.speed_rad_s))
    return max(-back, min(ahead, wanted))
