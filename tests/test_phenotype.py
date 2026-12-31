from dataclasses import FrozenInstanceError
from math import pi

import numpy as np
import pytest

from aether.environment.space import Space
from aether.organisms.cell import ProtoCell
from aether.organisms.genome import (
    Genome,
    G0,
    generate_founder_genomes,
)
from aether.organisms.phenotype import express_genome
from aether.organisms.population import generate_population


def test_ancestral_geometry():
    p = express_genome(G0)

    assert p.natural_diameter == pytest.approx(1.0)
    assert p.surface_area == pytest.approx(pi)
    assert p.volume == pytest.approx(pi / 6)
    assert p.relative_volume == pytest.approx(1.0)
    assert p.relative_surface_area == pytest.approx(1.0)
    assert p.surface_to_volume_ratio == pytest.approx(6.0)


def test_ancestral_capacities():
    p = express_genome(G0)

    assert p.energy_capacity == pytest.approx(100)
    assert p.water_capacity == pytest.approx(100)
    assert p.nutrient_capacity == pytest.approx(20)


def test_ancestral_physiology():
    p = express_genome(G0)

    assert p.natural_biomass == pytest.approx(1)
    assert p.membrane_permeability == pytest.approx(1)
    assert p.exchange_potential == pytest.approx(1)
    assert p.waste_tolerance == pytest.approx(10)


def test_phenotype_immutability():
    p = express_genome(G0)

    with pytest.raises(FrozenInstanceError):
        p.natural_biomass = 5.0


@pytest.mark.parametrize(
    "size, diameter",
    [
        (0.0, 0.5),
        (0.5, 1.0),
        (1.0, 2.0),
    ]
)
def test_diameter_expression(size, diameter):
    p = express_genome(Genome(size=size))

    assert p.natural_diameter == pytest.approx(diameter)


def test_geometry_scaling():
    small = express_genome(Genome(size=0.0))
    large = express_genome(Genome(size=1.0))

    assert large.surface_area / small.surface_area == pytest.approx(16)
    assert large.volume / small.volume == pytest.approx(64)


def test_storage_conservation():
    genomes = generate_founder_genomes(42, 500, 2.0)

    for genome in genomes:
        p = express_genome(genome)

        assert p.total_storage_fraction == pytest.approx(0.70)

        assert p.energy_fraction > 0
        assert p.water_fraction > 0
        assert p.nutrient_fraction > 0


def test_energy_storage_tradeoff():
    low = express_genome(Genome(energy_storage=0.0))
    high = express_genome(Genome(energy_storage=1.0))

    assert high.energy_capacity > low.energy_capacity
    assert high.water_capacity < low.water_capacity
    assert high.nutrient_capacity < low.nutrient_capacity


def test_water_storage_tradeoff():
    low = express_genome(Genome(water_storage=0.0))
    high = express_genome(Genome(water_storage=1.0))

    assert high.water_capacity > low.water_capacity
    assert high.energy_capacity < low.energy_capacity
    assert high.nutrient_capacity < low.nutrient_capacity


def test_permeability_effect():
    low = express_genome(
        Genome(membrane_permeability=0.0)
    )

    high = express_genome(
        Genome(membrane_permeability=1.0)
    )

    assert high.exchange_potential == pytest.approx(
        low.exchange_potential * 4
    )


def test_specific_exchange():
    genomes = generate_founder_genomes(42, 100)

    for genome in genomes:
        p = express_genome(genome)

        specific_exchange = (
            p.exchange_potential / p.natural_biomass
        )

        expected = (
            p.membrane_permeability / p.natural_diameter
        )

        assert specific_exchange == pytest.approx(expected)


def test_waste_tolerance():
    low = express_genome(Genome(waste_tolerance=0.0))
    high = express_genome(Genome(waste_tolerance=1.0))

    assert low.waste_tolerance == pytest.approx(5)
    assert high.waste_tolerance == pytest.approx(20)


def test_cell_phenotype_access():
    cell = ProtoCell(
        cell_id=1,
        generation=0,
        x=1,
        y=1,
        genome=Genome(size=0.75)
    )

    assert cell.phenotype == express_genome(cell.genome)


def test_founder_initialization():
    ground = np.ones((100, 100), dtype=bool)
    space = Space(width=100, height=100)

    cells = generate_population(
        ground, space, seed=42, count=500
    )

    assert len(cells) == 500

    for cell in cells:
        p = cell.phenotype

        assert cell.diameter == pytest.approx(
            p.natural_diameter
        )

        assert cell.biomass == pytest.approx(
            p.natural_biomass
        )

        assert cell.energy == pytest.approx(
            p.energy_capacity * 0.50
        )

        assert cell.hydration == pytest.approx(
            p.water_capacity * 0.80
        )

        assert cell.nutrients == pytest.approx(
            p.nutrient_capacity * 0.50
        )


def test_zero_diversity_preserves_ancestral_state():
    ground = np.ones((20, 20), dtype=bool)
    space = Space(width=20, height=20)

    cells = generate_population(
        ground, space, seed=42, count=100, diversity=0.0
    )

    for cell in cells:
        assert cell.diameter == pytest.approx(1)
        assert cell.biomass == pytest.approx(1)
        assert cell.energy == pytest.approx(50)
        assert cell.hydration == pytest.approx(80)
        assert cell.nutrients == pytest.approx(10)