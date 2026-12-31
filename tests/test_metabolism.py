from copy import deepcopy
from dataclasses import replace

import numpy as np
import pytest

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.environment.space import Space
from aether.organisms.accounting import Inventory, Ledger
from aether.organisms.biology import advance_biology
from aether.organisms.cell import ProtoCell
from aether.organisms.genome import Genome
from aether.organisms.metabolism import convert, store_waste
from aether.organisms.settings import MetabolismConfig, MovementConfig


def domain(**params):
    cfg = WorldConfig(width=6, height=5, space=Space(6, 5), metabolism=MetabolismConfig(**params),
                      movement=MovementConfig(max_speed=0))
    env = Environment.founded(cfg)
    env.population = [ProtoCell(1, 0, .5, .5)]
    env.world.soil.ground[0, 0] = True
    env.lake_id[0, 0] = 0
    env.world.soil.capacity[0, 0] = 10
    env.resources.nutrients[0, 0] = 10
    env.resources.moisture[0, 0] = 1
    return env


def test_fair_competition_unequal_requests_exact_same_when_reversed():
    a = domain(conversion_rate=0)
    a.population.append(ProtoCell(2, 0, .1, .1, genome=Genome(membrane_permeability=1)))
    a.resources.nutrients[0, 0] = .3
    b = deepcopy(a)
    b.population.reverse()
    first, second = advance_biology(a), advance_biology(b)
    assert first == second and first.withdrawn == .3 and first.contested_tiles == 1
    assert a.population == b.population[::-1]
    assert [c.nutrients for c in a.population] == pytest.approx([10.1, 10.2])
    assert a.resources.nutrients[0, 0] == 0
    np.testing.assert_array_equal(a.resources.nutrients, b.resources.nutrients)
    assert first.water_in == pytest.approx(7.2) and first.water_out == 0
    assert first.maintenance == pytest.approx(2.3)


@pytest.mark.parametrize("stock,returned,overflow", [(10, 0, 3), (9, 1, 2), (2, 3, 0)])
def test_return_and_local_overflow(stock, returned, overflow):
    env = domain()
    c, ledger = env.population[0], Ledger()
    c.nutrients = 18
    env.resources.nutrients[0, 0] = stock
    before = Inventory.sample(env)
    store_waste(c, 5, env, (0, 0), ledger)
    assert env.overflow[0, 0] == pytest.approx(overflow)
    assert env.resources.nutrients[0, 0] == pytest.approx(stock + returned)
    assert c.energy == 50 and c.hydration == 80
    assert max(map(abs, Inventory.sample(env).residuals(before, ledger).values())) < 1e-12


@pytest.mark.parametrize("waste_yield,used,displaced", [(0, 1, 0), (.5, 1, 0), (1, 1, 0), (2, .5, .5)])
def test_reaction_frees_its_own_space_and_limits_input(waste_yield, used, displaced):
    env = domain(conversion_rate=2, waste_yield=waste_yield)
    c, ledger = env.population[0], Ledger()
    c.nutrients, c.waste = 1, c.phenotype.nutrient_capacity - 1
    convert(c, env, (0, 0), 1, ledger)
    assert ledger.consumed == pytest.approx(used)
    assert ledger.displaced == pytest.approx(displaced)
    assert ledger.produced_waste == pytest.approx(used * waste_yield)
    assert c.energy == pytest.approx(50 + 5 * used)
    assert c.nutrients == pytest.approx(1 - used - displaced)


def test_efficiency_and_full_energy_do_not_waste_substrate():
    env = domain(conversion_rate=1)
    c, ledger = env.population[0], Ledger()
    c.genome = replace(c.genome, energy_efficiency=1)
    c.energy = c.phenotype.energy_capacity - 3.75
    convert(c, env, (0, 0), 1, ledger)
    convert(c, env, (0, 0), 1, ledger)
    assert ledger.consumed == pytest.approx(.5)
    assert c.energy == c.phenotype.energy_capacity and c.nutrients == pytest.approx(9.5)


def test_flood_blocks_intake_and_motion_but_waste_is_accounted():
    env = domain()
    c = env.population[0]
    c.waste = 8
    env.lake_id[0, 0] = 1
    before = Inventory.sample(env)
    ledger = advance_biology(env)
    assert c.position == (.5, .5) and ledger.water_in == ledger.withdrawn == 0
    assert ledger.passive > 0 and ledger.active > 0 and ledger.water_out > 0
    assert env.waste[0, 0] == ledger.active + ledger.passive
    assert max(map(abs, Inventory.sample(env).residuals(before, ledger).values())) < 1e-12


def test_extreme_tiles_cannot_issue_sub_precision_awards():
    env = domain(conversion_rate=0)
    env.world.soil.capacity[0, 0] = 2**56
    env.resources.nutrients[0, 0] = 2**55
    ledger = advance_biology(env)
    assert ledger.withdrawn == 0 and env.population[0].nutrients == 10
    store_waste(env.population[0], 11, env, (0, 0), ledger)
    assert ledger.returned == 0 and ledger.overflow == pytest.approx(1)


def test_unexplained_transfers_are_detected_separately():
    env = domain()
    original = Inventory.sample(env)
    ledger = advance_biology(env)
    env.population[0].energy += 1
    env.resources.nutrients[0, 0] -= 1
    residual = Inventory.sample(env).residuals(original, ledger)
    assert residual["soil"] == pytest.approx(-1)
    assert residual["energy"] == pytest.approx(1)


def test_repeated_local_displacement_cannot_multiply_nutrients():
    env = domain()
    c = env.population[0]
    log = Ledger()
    c.nutrients = 18
    first = store_waste(c, 25, env, (0, 0), log)
    second = store_waste(c, 25, env, (0, 0), log)
    assert first.rejected_waste == pytest.approx(5) and second.rejected_waste == 25
    assert log.overflow == pytest.approx(18) and log.returned == 0
    assert log.displaced == pytest.approx(18) and c.nutrients == 0
