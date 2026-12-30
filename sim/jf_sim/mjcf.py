"""The model MuJoCo reads, written from a robot and a world. Only text: physics.py loads it.

Each part has its frame at the joint that carries it, turned as drawn. Its mass and inertia are those of the
design, never those of its shape.
"""

from xml.etree.ElementTree import Element, SubElement, indent, tostring

from .motors import tuned
from .robot import Box, Joint, Part, Robot, Vector, Wheel
from .worlds import World

STEP_S = 0.002
# How a contact or a stop pushes back: within two steps, the least MuJoCo can hold, and without a bounce.
HARD = f"{2 * STEP_S} 1"
ROBOT, GROUND = "1", "2"
PARTS, WHEELS, BLOCKS = "0.9 0.45 0.15 1", "0.15 0.15 0.18 1", "0.35 0.55 0.75 1"


def write_model(robot: Robot, world: World) -> str:
    root = Element("mujoco", model=f"{robot.name} in {world.name}")
    # A limit written down is a limit kept, and no mass is ever guessed from a shape.
    SubElement(root, "compiler", angle="radian", autolimits="true", inertiafromgeom="false")
    SubElement(root, "option", timestep=str(STEP_S), integrator="implicitfast")
    looks = SubElement(root, "asset")
    squares = {"rgb1": "0.75 0.78 0.8", "rgb2": "0.6 0.64 0.68", "width": "256", "height": "256"}
    SubElement(looks, "texture", name="squares", type="2d", builtin="checker", **squares)
    # Squares of 0.25 m, so that a film shows how far it drives.
    SubElement(looks, "material", name="squares", texture="squares", texrepeat="2 2", texuniform="true")
    place = SubElement(root, "worldbody")
    shade = _numbers([world.light] * 3)
    SubElement(place, "light", pos="0 0 3", dir="0 0 -1", directional="true", diffuse=shade)
    ground = {"contype": GROUND, "conaffinity": ROBOT, **_touch(world.friction)}
    SubElement(place, "geom", name="floor", type="plane", size="0 0 1", material="squares", **ground)
    for block in world.blocks:
        box = Box(block.size_m, block.tilt_rad)
        where = _numbers(block.centre_m)
        SubElement(place, "geom", name=block.id, pos=where, rgba=BLOCKS, **_shape(box), **ground)
    _part(place, robot, robot.root, None, (0, 0, 0), world.friction)
    motors = SubElement(root, "actuator")
    for joint in robot.joints:
        # Its torque falls with its speed inside the model: worked out before each step, it would come too
        # late for a leg of a few grams, which reaches its speed within one.
        most = joint.torque_nm
        curve = {"gainprm": _numbers([most]), "biasprm": _numbers([0, 0, -most / joint.speed_rad_s])}
        limits = {"ctrlrange": "-1 1", "forcerange": _numbers([-most, most])}
        SubElement(motors, "general", name=joint.id, joint=joint.id, biastype="affine", **curve, **limits)
    _sensors(SubElement(root, "sensor"), robot)
    indent(root)
    return tostring(root, encoding="unicode") + "\n"


def _part(
    into: Element, robot: Robot, part: Part, joint: Joint | None, origin: Vector, friction: float
) -> None:
    here = joint.position_m if joint else origin
    body = SubElement(into, "body", name=part.id, pos=_numbers(_minus(here, origin)))
    if joint:
        stop = {"solreflimit": HARD, "solimplimit": "0.95 0.99 0.001"}
        limits = {"range": _numbers(joint.angle_rad), **stop} if joint.angle_rad else {"limited": "false"}
        rotor = _numbers([tuned(joint).rotor_kg_m2])
        axis = _numbers(joint.axis)
        SubElement(body, "joint", name=joint.id, type="hinge", axis=axis, armature=rotor, **limits)
    else:
        SubElement(body, "freejoint", name="free")
    centre = _numbers(_minus(part.centre_m, here))
    inertia = _numbers(part.inertia_kg_m2)
    SubElement(body, "inertial", pos=centre, mass=_numbers([part.mass_kg]), fullinertia=inertia)
    # Parts meet the ground and each other; MuJoCo leaves out a part and the one that carries it.
    touch = {"contype": ROBOT, "conaffinity": "3", **_touch(friction)}
    colour = WHEELS if isinstance(part.shape, Wheel) else PARTS
    SubElement(body, "geom", name=part.id, pos=centre, rgba=colour, **_shape(part.shape), **touch)
    for sensor in robot.sensors:
        if sensor.part == part.id:
            at = _numbers(_minus(sensor.position_m, here))
            # A distance is measured along z of its site; an inertial sensor has its x where the design says.
            if sensor.kind == "distance":
                turn = {"zaxis": _numbers(sensor.direction)}
            else:
                turn = {"xyaxes": _numbers([*sensor.direction, *_across(sensor.direction)])}
            SubElement(body, "site", name=sensor.id, pos=at, **turn)
    parts = {part.id: part for part in robot.parts}
    for below in robot.joints:
        if below.parent == part.id:
            _part(body, robot, parts[below.child], below, here, friction)


def _sensors(into: Element, robot: Robot) -> None:
    for sensor in robot.sensors:
        if sensor.kind == "distance":
            SubElement(into, "rangefinder", name=sensor.id, site=sensor.id)
        else:
            SubElement(into, "accelerometer", name=f"{sensor.id}-acceleration", site=sensor.id)
            SubElement(into, "gyro", name=f"{sensor.id}-turning", site=sensor.id)
    for joint in robot.joints:
        SubElement(into, "jointpos", name=f"{joint.id}-angle", joint=joint.id)
        SubElement(into, "jointvel", name=f"{joint.id}-speed", joint=joint.id)


def _touch(friction: float) -> dict[str, str]:
    """Hard, as plastic on a floor is: by default MuJoCo lets a fallen body sink in by 8 mm."""
    return {"solref": HARD, "friction": _numbers([friction, 0.005, 0.0001])}


def _shape(shape) -> dict[str, str]:
    if isinstance(shape, Box):
        half = _numbers([size / 2 for size in shape.size_m])
        return {"type": "box", "size": half, "axisangle": _numbers([0, 1, 0, shape.tilt_rad])}
    return {"type": "cylinder", "size": _numbers([shape.radius_m, shape.width_m / 2]), "zaxis": "0 1 0"}


def _across(x: Vector) -> Vector:
    """A direction level and square to x, to its left; y itself for an x that points up."""
    return (-x[1], x[0], 0) if x[0] or x[1] else (0, 1, 0)


def _minus(a: Vector, b: Vector) -> Vector:
    return tuple(p - q for p, q in zip(a, b, strict=True))


def _numbers(values) -> str:
    return " ".join(repr(float(value)) for value in values)
