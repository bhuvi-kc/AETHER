from dataclasses import FrozenInstanceError, replace

import pytest

from aether.organisms.cell import ProtoCell
from aether.organisms.genome import Genome
from aether.organisms.physiology import calculate_physiology


def test_ancestral_snapshot_is_immutable_and_current():
    cell = ProtoCell(1, 0, 1, 1)
    before = replace(cell)
    p = calculate_physiology(cell)
    assert cell == before
    assert (p.energy_saturation, p.hydration_saturation, p.nutrient_saturation,
            p.shared_storage_saturation, p.free_storage, p.specific_exchange) == pytest.approx(
                (.5, .8, .5, .5, 10, 1))
    with pytest.raises(FrozenInstanceError):
        p.free_storage = 0
    cell.waste = 10
    assert calculate_physiology(cell).toxicity_pressure == 0
    cell.nutrients = 0
    cell.waste = cell.phenotype.nutrient_capacity
    full = calculate_physiology(cell)
    assert full.nutrient_saturation == full.effective_nutrient_capacity == 0
    assert full.waste_saturation == 1
    assert full.toxicity_pressure == pytest.approx(1)


def test_volume_scales_concentration_and_exchange():
    cell = ProtoCell(1, 0, 0, 0, genome=Genome(size=1), waste=16)
    p = calculate_physiology(cell)
    assert (p.energy_saturation, p.waste_concentration, p.specific_exchange) == pytest.approx((.0625, 2, .5))
    assert p.effective_nutrient_capacity == pytest.approx(144)


@pytest.mark.parametrize("invalid", [dict(energy=-1), dict(health=101), dict(hydration=float("nan")),
                                     dict(nutrients=15, waste=6), dict(waste=float("inf")), dict(biomass=0)])
def test_invalid_state(invalid):
    with pytest.raises(ValueError):
        calculate_physiology(ProtoCell(1, 0, 0, 0, **invalid))
