from copy import deepcopy

import pytest

from aether.organisms.accounting import Ledger
from aether.organisms.cell import ProtoCell
from aether.organisms.settings import MetabolismConfig, PhysiologyConfig
from aether.organisms.survival import survive


@pytest.mark.parametrize("cause,temperature,values", [
    ("starvation", 15, dict(energy=0)),
    ("dehydration", 15, dict(hydration=0)),
    ("thermal", -30, {}),
    ("toxicity", 15, dict(waste=15, nutrients=2)),
    ("starvation+thermal", 60, dict(energy=0)),
])
def test_damage_death_no_revival(cause, temperature, values):
    cell = ProtoCell(1, 0, 0, 0, health=.01, **values)
    cfg, rates, ledger = PhysiologyConfig(), MetabolismConfig(), Ledger()
    survive(cell, temperature, .5, cfg, rates, ledger)
    assert cell.health == 0 and cell.activity.death == cause and cell.age == .5
    corpse = deepcopy(cell)
    survive(cell, 15, 1, cfg, rates, ledger)
    assert cell == corpse and not ledger.repair_cost


def test_repair_uses_energy_and_respects_health_cap():
    c = ProtoCell(1, 0, 0, 0, health=99.9)
    ledger = Ledger()
    survive(c, 15, 1, PhysiologyConfig(), MetabolismConfig(), ledger)
    assert c.health == 100
    assert 50 - c.energy == pytest.approx(ledger.repair_cost)
    assert ledger.repair_cost == pytest.approx(.15)
