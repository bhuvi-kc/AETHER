"""Expression of inherited genetic traits into biological characteristics."""

from dataclasses import dataclass
from math import pi
from functools import lru_cache

from aether.organisms.genome import Genome


# Reference dimensions of the ancestral organism.
REFERENCE_DIAMETER = 1.0

REFERENCE_SURFACE_AREA = pi * REFERENCE_DIAMETER ** 2

REFERENCE_VOLUME = (
    pi * REFERENCE_DIAMETER ** 3 / 6
)

# Ancestral resource capacities.
REFERENCE_ENERGY_CAPACITY = 100.0
REFERENCE_WATER_CAPACITY = 100.0
REFERENCE_NUTRIENT_CAPACITY = 20.0

# Ancestral intracellular volume allocation.
STRUCTURAL_FRACTION = 0.30

REFERENCE_ENERGY_FRACTION = 0.25
REFERENCE_WATER_FRACTION = 0.30
REFERENCE_NUTRIENT_FRACTION = 0.15

# Structural characteristics.
REFERENCE_BIOMASS = 1.0

# Membrane characteristics.
REFERENCE_PERMEABILITY = 1.0

# Waste concentration tolerance.
REFERENCE_WASTE_TOLERANCE = 10.0

STORAGE_FRACTION = 1.0 - STRUCTURAL_FRACTION

@dataclass(frozen=True, slots=True)
class Phenotype:

    # Morphology
    natural_diameter: float
    surface_area: float
    volume: float

    # Relative geometry
    relative_surface_area: float
    relative_volume: float

    # Intracellular storage allocation
    energy_fraction: float
    water_fraction: float
    nutrient_fraction: float

    # Maximum resource capacities
    energy_capacity: float
    water_capacity: float
    nutrient_capacity: float

    # Structural characteristics
    natural_biomass: float

    # Membrane characteristics
    membrane_permeability: float
    exchange_potential: float

    # Physiological tolerance
    waste_tolerance: float

    # Multipliers on configurable ancestral rates
    metabolism: float
    uptake_efficiency: float
    energy_efficiency: float
    repair_efficiency: float
    speed_factor: float
    travel_cost_factor: float

    @property
    def surface_to_volume_ratio(self) -> float:
        return self.surface_area / self.volume

    @property
    def total_storage_fraction(self) -> float:
        return (
            self.energy_fraction
            + self.water_fraction
            + self.nutrient_fraction
        )


@lru_cache(maxsize=16384)
def express_genome(genome: Genome) -> Phenotype:
    """Calculate the inherited biological characteristics of a genome."""

    # Morphology
    natural_diameter = (
        REFERENCE_DIAMETER
        * 2.0 ** (2.0 * (genome.size - 0.5))
    )

    surface_area = pi * natural_diameter ** 2

    volume = pi * natural_diameter ** 3 / 6.0

    # Geometry relative to the ancestral organism.
    relative_surface_area = (
        surface_area / REFERENCE_SURFACE_AREA
    )

    relative_volume = (
        volume / REFERENCE_VOLUME
    )

    # Genetic storage preferences.
    energy_weight = (
        REFERENCE_ENERGY_FRACTION
        * 2.0 ** (2.0 * (genome.energy_storage - 0.5))
    )

    water_weight = (
        REFERENCE_WATER_FRACTION
        * 2.0 ** (2.0 * (genome.water_storage - 0.5))
    )

    nutrient_weight = REFERENCE_NUTRIENT_FRACTION

    # Combined demand for intracellular storage.
    total_weight = (
        energy_weight
        + water_weight
        + nutrient_weight
    )

    # Normalize preferences within available storage.
    energy_fraction = (
        STORAGE_FRACTION
        * energy_weight / total_weight
    )

    water_fraction = (
        STORAGE_FRACTION
        * water_weight / total_weight
    )

    nutrient_fraction = (
        STORAGE_FRACTION
        * nutrient_weight / total_weight
    )

    # Express absolute resource capacities.
    energy_capacity = (
        REFERENCE_ENERGY_CAPACITY
        * relative_volume
        * energy_fraction / REFERENCE_ENERGY_FRACTION
    )

    water_capacity = (
        REFERENCE_WATER_CAPACITY
        * relative_volume
        * water_fraction / REFERENCE_WATER_FRACTION
    )

    nutrient_capacity = (
        REFERENCE_NUTRIENT_CAPACITY
        * relative_volume
        * nutrient_fraction / REFERENCE_NUTRIENT_FRACTION
    )

    # Structural biomass at natural size.
    natural_biomass = (
        REFERENCE_BIOMASS
        * relative_volume
    )

    # Relative membrane permeability.
    membrane_permeability = (
        REFERENCE_PERMEABILITY
        * 2.0 ** (
            2.0 * (genome.membrane_permeability - 0.5)
        )
    )

    # Relative potential for environmental exchange.
    exchange_potential = (
        relative_surface_area
        * membrane_permeability
    )

    # Tolerable waste concentration.
    waste_tolerance = (
        REFERENCE_WASTE_TOLERANCE
        * 2.0 ** (
            2.0 * (genome.waste_tolerance - 0.5)
        )
    )

    return Phenotype(
        natural_diameter=natural_diameter,
        surface_area=surface_area,
        volume=volume,

        relative_surface_area=relative_surface_area,
        relative_volume=relative_volume,

        energy_fraction=energy_fraction,
        water_fraction=water_fraction,
        nutrient_fraction=nutrient_fraction,

        energy_capacity=energy_capacity,
        water_capacity=water_capacity,
        nutrient_capacity=nutrient_capacity,

        natural_biomass=natural_biomass,

        membrane_permeability=membrane_permeability,
        exchange_potential=exchange_potential,

        waste_tolerance=waste_tolerance,
        metabolism=0.5 + genome.metabolic_rate,
        uptake_efficiency=0.5 + genome.nutrient_efficiency,
        energy_efficiency=0.5 + genome.energy_efficiency,
        repair_efficiency=0.5 + genome.repair_efficiency,
        speed_factor=(0.5 + genome.movement_speed) / natural_diameter ** 0.5,
        travel_cost_factor=natural_biomass / (0.5 + genome.movement_efficiency),
    )
