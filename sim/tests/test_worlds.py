"""Each world loads in MuJoCo with the robot standing in it."""

import pytest

from jf_sim import worlds
from jf_sim.invented import WHEEL_RADIUS, design
from jf_sim.physics import Simulation
from jf_sim.robot import read_robot

ROBOT = read_robot(design())
WORLDS = [
    worlds.flat(),
    worlds.ramp(),
    worlds.obstacles(),
    worlds.bump(WHEEL_RADIUS / 4, 0.0676),
    worlds.bump(WHEEL_RADIUS / 4, 0.0676, length_m=2),
]


@pytest.mark.parametrize("world", WORLDS, ids=lambda world: world.name)
def test_the_robot_stands_on_its_wheels_in_every_world(world):
    simulation = Simulation(ROBOT, world)
    names = {
        frozenset(simulation.model.geom(end).name for end in (contact.geom1, contact.geom2))
        for contact in simulation.data.contact
    }
    # Nothing else touches: no block stands where the robot starts.
    assert names == {frozenset(("floor", "left-wheel")), frozenset(("floor", "right-wheel"))}
    simulation.step({})
    assert simulation.warnings == 0


def test_friction_and_light_reach_the_model():
    simulation = Simulation(ROBOT, worlds.ramp(friction=0.3, light=0.2))
    for name in ("floor", "slope", "left-wheel"):
        assert simulation.model.geom(name).friction[0] == pytest.approx(0.3)
    assert simulation.model.light(0).diffuse[0] == pytest.approx(0.2)
