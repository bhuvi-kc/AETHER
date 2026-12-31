"""Genetic representation of AETHER organisms."""

from dataclasses import dataclass, fields
from math import isfinite
from types import MappingProxyType

import numpy as np


@dataclass(frozen=True, slots=True)
class Genome:

    # Morphology
    size: float = 0.50
    membrane_permeability: float = 0.50

    # Metabolism
    metabolic_rate: float = 0.50
    nutrient_efficiency: float = 0.50
    energy_efficiency: float = 0.50

    # Physiology
    energy_storage: float = 0.50
    water_storage: float = 0.50
    waste_tolerance: float = 0.50
    repair_efficiency: float = 0.50

    # Environmental adaptation
    temperature_optimum: float = 0.50
    temperature_tolerance: float = 0.50
    water_tolerance: float = 0.15

    # Locomotion
    movement_speed: float = 0.50
    movement_efficiency: float = 0.50

    # Sensory
    sensory_range: float = 0.50
    sensory_accuracy: float = 0.50

    # Reproduction
    reproduction_threshold: float = 0.50
    offspring_investment: float = 0.50

    # Pigmentation
    pigment_hue: float = 0.50
    pigment_saturation: float = 0.70
    pigment_brightness: float = 0.85

    def __post_init__(self) -> None:
        for gene in fields(self):
            value = getattr(self, gene.name)

            if (
                type(value) not in (int, float)
                or not isfinite(value)
                or not 0.0 <= value <= 1.0
            ):
                raise ValueError(
                    f"{gene.name} must be a finite number between 0 and 1"
                )


G0 = Genome()

# Standard deviation of each gene in the founding population.
GENE_VARIATION = MappingProxyType({

    # Morphology
    "size": 0.03,
    "membrane_permeability": 0.06,

    # Metabolism
    "metabolic_rate": 0.08,
    "nutrient_efficiency": 0.08,
    "energy_efficiency": 0.08,

    # Physiology
    "energy_storage": 0.07,
    "water_storage": 0.07,
    "waste_tolerance": 0.08,
    "repair_efficiency": 0.06,

    # Environmental adaptation
    "temperature_optimum": 0.10,
    "temperature_tolerance": 0.09,
    "water_tolerance": 0.04,

    # Locomotion
    "movement_speed": 0.07,
    "movement_efficiency": 0.07,

    # Sensory
    "sensory_range": 0.06,
    "sensory_accuracy": 0.06,

    # Reproduction
    "reproduction_threshold": 0.05,
    "offspring_investment": 0.05,

    # Pigmentation
    "pigment_hue": 0.22,
    "pigment_saturation": 0.08,
    "pigment_brightness": 0.05,
})

def generate_genome(
    rng: np.random.Generator,
    diversity: float = 1.0,
    ancestor: Genome = G0,
) -> Genome:
    """Generate a founding genome using bounded Gaussian variation."""

    if (
        type(diversity) not in (int, float)
        or not 0.0 <= diversity <= 2.0
        or not isfinite(diversity)
    ):
        raise ValueError(
            "diversity must be a finite number between 0 and 2"
        )

    if diversity == 0.0:
        return ancestor

    genes = {}

    for gene in fields(ancestor):
        name = gene.name

        mean = getattr(ancestor, name)
        deviation = GENE_VARIATION[name] * diversity

        while True:
            value = float(rng.normal(mean, deviation))

            if 0.0 <= value <= 1.0:
                break

        genes[name] = value

    return Genome(**genes)

def generate_founder_genomes(
    seed: int,
    count: int,
    diversity: float = 1.0,
) -> list[Genome]:
    """Generate reproducible genomes for a founding population."""

    if type(count) is not int or count < 0:
        raise ValueError("count must be a non-negative integer")

    rng = np.random.default_rng([seed, 302])

    return [
        generate_genome(rng, diversity)
        for _ in range(count)
    ]