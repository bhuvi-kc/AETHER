from copy import deepcopy
from dataclasses import replace

import numpy as np
import pytest

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.environment.space import Space
from aether.organisms.accounting import Inventory
from aether.organisms.biology import advance_biology
from aether.organisms.physiology import calculate_physiology
from aether.organisms.settings import BiologyConfig


@pytest.mark.parametrize("seed,count,level", [(1, 0, .4), (42, 12, 1), (72, 25, .4), (73, 100, .3)])
def test_clock_order_and_accounting(seed, count, level):
    cfg = WorldConfig(width=31, height=27, space=Space(24, 13), seed=seed, sea_level=level,
                      biology=BiologyConfig(initial_population=count))
    env = Environment.founded(cfg)
    other = deepcopy(env)
    assert len(env.population) == (0 if level == 1 else count)
    other.population.reverse()
    for _ in range(24):
        env.step_environment()
        before = Inventory.sample(env)
        log = advance_biology(env)
        assert max(map(abs, Inventory.sample(env).residuals(before, log).values())) < 1e-8
        other.step()
        assert env.population == other.population[::-1] and log == other.ledger
        for cell in env.population:
            assert cfg.space.contains(*cell.position)
            assert calculate_physiology(cell).shared_storage_saturation <= 1 + 1e-12
    np.testing.assert_array_equal(env.waste, other.waste)
    np.testing.assert_array_equal(env.resources.nutrients, other.resources.nutrients)


def test_scheduler_pause_speed_single_step_subdivision_and_disabled():
    base = WorldConfig(width=28, height=19, biology=BiologyConfig(initial_population=8))
    cfg = replace(base, clock=replace(base.clock, tick_hours=3))
    sim = Environment.founded(cfg)
    fast = deepcopy(sim)
    assert sim.advance(100) == 0 and sim.population == fast.population
    sim.step()
    assert sim.paused and sim.population[0].age == sim.biological_hours == 3
    sim.paused = fast.paused = False
    fast.speed = 4
    assert fast.advance(.5) == 4
    for _ in range(12):
        sim.advance(.125)
    assert sim.population == fast.population
    assert sim.tick == fast.tick == 4
    disabled = Environment.founded(replace(cfg, biology=replace(cfg.biology, enabled=False)))
    before = deepcopy(disabled.population)
    disabled.step()
    assert disabled.population == before and disabled.biological_hours == 0


def test_dead_cells_never_run_actions_or_move_on_fatal_step():
    env = Environment.founded(WorldConfig(width=30, height=20, biology=BiologyConfig(initial_population=1)))
    c = env.population[0]
    position = c.position
    c.health = .001
    c.hydration = 0
    c.waste = 8
    env.step()
    assert c.position == position and not c.is_alive and c.activity.event == 0
    corpse = deepcopy(c)
    for _ in range(4):
        env.step()
        assert c == corpse and env.ledger == type(env.ledger)()


@pytest.mark.parametrize("table,option,bad", [
    ("biology", "enabled", 0), ("biology", "initial_population", 1.1), ("biology", "max_step_hours", 0),
    ("genetics", "diversity", 2.1), ("movement", "cost_per_su", 0), ("movement", "rest_probability", 2),
    ("physiology", "thermal_span", float("inf")), ("physiology", "optimum_min", 70),
    ("excretion", "energy_cost", 0), ("metabolism", "repair_cost", -1), ("metabolism", "water_loss", float("nan"))
])
def test_validation(table, option, bad):
    with pytest.raises(ValueError, match=table):
        WorldConfig.from_mapping({"world": {}, table: {option: bad}})
