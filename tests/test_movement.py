from copy import deepcopy
from math import pi

import pytest

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.environment.space import Space
from aether.organisms.behaviour import explore
from aether.organisms.cell import ProtoCell
from aether.organisms.movement import MotorCommand, move
from aether.organisms.settings import MovementConfig


def flat(resolution=1):
    env = Environment.founded(WorldConfig(width=12 * resolution, height=6 * resolution, space=Space(12, 6),
                                          movement=MovementConfig(max_speed=1, turn_rate=pi/2, cost_per_su=2)))
    env.world.soil.ground[:] = True
    env.lake_id[:] = 0
    env.world.terrain.slope[:] = 0
    return env


FORWARD = MotorCommand(1, 0)


@pytest.mark.parametrize("resolution", [1, 2, 5])
def test_physical_motion_and_turns(resolution):
    env, c = flat(resolution), ProtoCell(1, 0, 1, 1)
    assert move(c, FORWARD, env, 2).distance == 2
    assert c.position == (3, 1)
    move(c, MotorCommand(1, 1), env, 1)
    assert c.position == pytest.approx((3, 2)) and c.orientation == pytest.approx(pi/2)
    assert c.energy == 44


def test_partial_energy_and_slope():
    env, c = flat(), ProtoCell(1, 0, .5, .5, energy=1)
    result = move(c, FORWARD, env, 3)
    assert result.distance == .5 and c.energy == 0 and result.cost == 1
    env.world.terrain.slope[:] = .1
    c.energy = 10
    result = move(c, FORWARD, env, 1)
    assert result.distance == pytest.approx(1 / 2.4)
    assert result.cost / result.distance == pytest.approx(4.8)


@pytest.mark.parametrize("barrier", ["coast", "lake", "edge"])
def test_sweep_stops_at_first_blocked_boundary(barrier):
    env, c = flat(5), ProtoCell(1, 0, .1, .5)
    if barrier == "coast":
        env.world.soil.ground[:, 12] = False
    elif barrier == "lake":
        env.lake_id[:, 12] = 1
    result = move(c, FORWARD, env, 20)
    boundary = 12 if barrier == "edge" else 2.4
    assert boundary - .00001 < c.x < boundary and result.blocked
    assert result.cost == pytest.approx(2 * (c.x - .1))
    assert move(c, FORWARD, env, 20).distance < 1e-7


def test_corner_cutting_and_zero_time():
    env, c = flat(), ProtoCell(1, 0, .5, .5, orientation=pi/4)
    env.world.soil.ground[0, 1] = False
    copy = deepcopy(c)
    assert move(c, MotorCommand(1, 1), env, 0).distance == 0 and c == copy
    assert move(c, FORWARD, env, 4).blocked and c.x < 1 and c.y < 1


def test_exploration_events_are_independent_and_reproducible():
    def commands(ident):
        c = ProtoCell(ident, 0, 1, 1)
        return [explore(c, 27, 1, MovementConfig()) for _ in range(100)]
    first = commands(1)
    assert first != commands(2) and first == commands(1)
    assert any(m.throttle == 0 for m in first) and any(m.throttle > 0 for m in first)
    assert first[0] == first[1]


@pytest.mark.parametrize("args", [(1.1, 0), (-1, 0), (0, -2), (1, float("nan"))])
def test_invalid_commands(args):
    with pytest.raises(ValueError):
        MotorCommand(*args)
