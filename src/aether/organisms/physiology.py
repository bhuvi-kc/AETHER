"""Read-only conditions of fully grown cells. Revisit volume and mass at growth."""
from dataclasses import dataclass
from math import isfinite

from .cell import ProtoCell

WASTE_STORAGE_FACTOR = 1.0


@dataclass(frozen=True, slots=True)
class Physiology:
    energy_saturation: float
    hydration_saturation: float
    nutrient_saturation: float
    effective_nutrient_capacity: float
    shared_storage_saturation: float
    free_storage: float
    waste_concentration: float
    waste_saturation: float
    toxicity_pressure: float
    specific_exchange: float


def nonnegative(value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
        raise ValueError("Expected a finite nonnegative quantity")


def calculate_physiology(cell: ProtoCell) -> Physiology:
    p = cell.phenotype
    for value in (cell.energy, cell.hydration, cell.nutrients, cell.waste, cell.biomass,
                  cell.health, cell.age, cell.diameter):
        nonnegative(value)
    occupancy = cell.waste * WASTE_STORAGE_FACTOR
    occupied = cell.nutrients + occupancy
    capacity = p.nutrient_capacity
    if (cell.energy > p.energy_capacity + 1e-10 or cell.hydration > p.water_capacity + 1e-10
            or occupied > capacity + 1e-10 or cell.health > 100 or not cell.biomass or not cell.diameter):
        raise ValueError("Invalid cell geometry or reserves outside capacity")
    effective = max(0.0, capacity - occupancy)
    concentration = cell.waste / p.relative_volume
    return Physiology(
        cell.energy / p.energy_capacity, cell.hydration / p.water_capacity,
        cell.nutrients / effective if effective else 0.0, effective,
        occupied / capacity, max(0.0, capacity - occupied),
        concentration, occupancy / capacity, max(0.0, concentration / p.waste_tolerance - 1),
        p.exchange_potential / p.natural_biomass,
    )


@dataclass(frozen=True, slots=True)
class WasteAllocation:
    requested_waste: float
    accepted_waste: float
    rejected_waste: float
    displaced_nutrients: float
    resulting_waste: float
    resulting_nutrients: float


def allocate_waste(cell: ProtoCell, amount: float) -> WasteAllocation:
    """Plan waste storage without making a transfer or mutating the cell."""
    nonnegative(amount)
    nonnegative(cell.nutrients)
    nonnegative(cell.waste)
    capacity = cell.phenotype.nutrient_capacity
    maximum = capacity / WASTE_STORAGE_FACTOR
    if cell.nutrients + cell.waste * WASTE_STORAGE_FACTOR > capacity + 1e-10:
        raise ValueError("Shared compartment already over capacity")
    accepted = min(amount, max(0.0, maximum - cell.waste))
    waste = cell.waste + accepted
    retained = min(cell.nutrients, max(0.0, capacity - waste * WASTE_STORAGE_FACTOR))
    return WasteAllocation(amount, accepted, amount - accepted, cell.nutrients - retained, waste, retained)
