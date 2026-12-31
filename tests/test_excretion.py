import pytest

from aether.organisms.accounting import Ledger
from aether.organisms.cell import ProtoCell
from aether.organisms.excretion import excrete
from aether.organisms.settings import ExcretionConfig


def test_passive_gradient_no_inflow_and_limited_by_supply():
    c = ProtoCell(1, 0, 1, 1, waste=5)
    cfg, log = ExcretionConfig(passive_coefficient=.5), Ledger()
    assert excrete(c, 10, 1, cfg, log) == 0
    assert excrete(c, 1, 1, cfg, log) == 2
    assert excrete(c, 0, 10, cfg, log) == 3
    assert c.energy == 50 and c.waste == 0 and log.passive == 5


def test_active_fee_once_across_substeps_and_only_on_release():
    cfg = ExcretionConfig(passive_coefficient=0, activation_cost=1, active_rate=2, energy_cost=2)
    c, log = ProtoCell(1, 0, 1, 1, waste=10, energy=1), Ledger()
    assert excrete(c, 0, 1, cfg, log) == 0
    assert c.energy == 1 and not c.activity.active
    c.energy = 6
    for _ in range(2):
        assert excrete(c, 0, .5, cfg, log) == 1
    assert c.energy == 1 and c.activity.active
    assert excrete(c, 0, 1, cfg, log) == .5
    assert c.energy == 0 and log.active == 2.5 and log.excretion_cost == 6
    assert excrete(c, 0, 1, cfg, log) == 0
    assert not c.activity.active


def test_command_overrides_rule_and_release_cannot_exceed_supply():
    c, log = ProtoCell(1, 0, 0, 0, waste=.2), Ledger()
    assert excrete(c, 3, 1, ExcretionConfig(), log, request_active=True) == .2
    assert c.waste == 0 and not c.activity.active
