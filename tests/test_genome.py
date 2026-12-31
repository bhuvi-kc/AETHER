from dataclasses import FrozenInstanceError, fields

import numpy as np
import pytest

from aether.environment.space import Space
from aether.organisms.genome import (
    Genome,
    G0,
    GENE_VARIATION,
    generate_genome,
    generate_founder_genomes,
)
from aether.organisms.population import generate_population


def test_ancestral_genome():
    assert G0 == Genome()
    assert len(fields(Genome)) == 21


def test_genome_immutability():
    with pytest.raises(FrozenInstanceError):
        G0.size = 0.8


def test_gene_variation_coverage():
    names = {gene.name for gene in fields(Genome)}

    assert names == set(GENE_VARIATION)


@pytest.mark.parametrize(
    "value",
    [-0.1, 1.1, float("nan"), float("inf"), True, "0.5"]
)
def test_invalid_gene_values(value):
    with pytest.raises(ValueError):
        Genome(size=value)


def test_deterministic_generation():
    first = generate_founder_genomes(42, 500)
    second = generate_founder_genomes(42, 500)

    assert first == second


def test_different_seeds():
    first = generate_founder_genomes(42, 100)
    second = generate_founder_genomes(43, 100)

    assert first != second


def test_zero_diversity():
    genomes = generate_founder_genomes(
        seed=42,
        count=500,
        diversity=0.0
    )

    assert all(genome == G0 for genome in genomes)


def test_genetic_uniqueness():
    genomes = generate_founder_genomes(42, 500)

    assert len(set(genomes)) == 500


def test_gene_boundaries():
    genomes = generate_founder_genomes(
        seed=42,
        count=1000,
        diversity=2.0
    )

    for genome in genomes:
        for gene in fields(genome):
            value = getattr(genome, gene.name)

            assert 0.0 <= value <= 1.0


def test_diversity_affects_variance():
    low = generate_founder_genomes(42, 1000, 0.5)
    high = generate_founder_genomes(42, 1000, 1.5)

    low_std = np.std([g.metabolic_rate for g in low])
    high_std = np.std([g.metabolic_rate for g in high])

    assert high_std > low_std


def test_genome_distribution():
    genomes = generate_founder_genomes(42, 2000)

    rates = [g.metabolic_rate for g in genomes]

    assert np.mean(rates) == pytest.approx(0.50, abs=0.01)
    assert np.std(rates) == pytest.approx(0.08, abs=0.01)


@pytest.mark.parametrize(
    "diversity",
    [-1.0, 2.1, float("nan"), float("inf"), True]
)
def test_invalid_diversity(diversity):
    rng = np.random.default_rng(42)

    with pytest.raises(ValueError):
        generate_genome(rng, diversity)


def test_empty_founder_population():
    assert generate_founder_genomes(42, 0) == []


def test_genetics_does_not_change_spawning():
    ground = np.ones((100, 100), dtype=bool)
    space = Space(width=100, height=100)

    first = generate_population(
        ground, space, 42, 500, 0.0
    )

    second = generate_population(
        ground, space, 42, 500, 1.5
    )

    assert len(first) == len(second) == 500

    for a, b in zip(first, second):
        assert a.position == b.position
        assert a.orientation == b.orientation

    assert any(
        a.genome != b.genome
        for a, b in zip(first, second)
    )


def test_founders_spawn_on_valid_ground():
    ground = np.zeros((100, 100), dtype=bool)

    ground[20:80, 20:80] = True

    space = Space(width=100, height=100)

    cells = generate_population(
        ground, space, seed=42, count=500
    )

    assert len(cells) == 500

    for cell in cells:
        row = int(cell.y)
        column = int(cell.x)

        assert ground[row, column]