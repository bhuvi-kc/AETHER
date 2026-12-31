"""Biological fluxes for one environment tick, including all substeps."""
from dataclasses import dataclass, fields
from math import fsum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aether.environment.simulation import Environment


@dataclass(slots=True)
class Ledger:
    withdrawn: float = 0.0
    consumed: float = 0.0
    displaced: float = 0.0
    returned: float = 0.0
    overflow: float = 0.0
    produced_waste: float = 0.0
    passive: float = 0.0
    active: float = 0.0
    produced_energy: float = 0.0
    maintenance: float = 0.0
    excretion_cost: float = 0.0
    repair_cost: float = 0.0
    movement_cost: float = 0.0
    water_in: float = 0.0
    water_out: float = 0.0
    distance: float = 0.0
    contested_tiles: int = 0

    def add(self, other: "Ledger") -> None:
        for item in fields(self):
            setattr(self, item.name, getattr(self, item.name) + getattr(other, item.name))


@dataclass(frozen=True, slots=True)
class Inventory:
    soil: float
    stored: float
    overflow: float
    internal_waste: float
    expelled: float
    energy: float
    water: float

    @classmethod
    def sample(cls, env: "Environment") -> "Inventory":
        """Include retained corpses. Sample on either side of biology alone."""
        cells = env.population
        return cls(float(env.resources.nutrients.sum()), fsum(c.nutrients for c in cells),
                   float(env.overflow.sum()), fsum(c.waste for c in cells), float(env.waste.sum()),
                   fsum(c.energy for c in cells), fsum(c.hydration for c in cells))

    def residuals(self, before: "Inventory", flux: Ledger) -> dict[str, float]:
        return {
            "soil": self.soil - before.soil + flux.withdrawn - flux.returned,
            "stored": self.stored - before.stored - flux.withdrawn + flux.consumed + flux.displaced,
            "overflow": self.overflow - before.overflow - flux.overflow,
            "displacement": flux.displaced - flux.returned - flux.overflow,
            "internal_waste": self.internal_waste - before.internal_waste - flux.produced_waste
                              + flux.passive + flux.active,
            "expelled": self.expelled - before.expelled - flux.passive - flux.active,
            "energy": self.energy - before.energy - flux.produced_energy + flux.maintenance
                      + flux.excretion_cost + flux.repair_cost + flux.movement_cost,
            "water": self.water - before.water - flux.water_in + flux.water_out,
        }
