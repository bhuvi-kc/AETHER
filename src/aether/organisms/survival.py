"""Separate stress intensities, damage rates, mortality and paid recovery."""
from dataclasses import dataclass

from .accounting import Ledger
from .cell import ProtoCell
from .physiology import Physiology, calculate_physiology, nonnegative
from .settings import MetabolismConfig, PhysiologyConfig

CAUSES = ("starvation", "dehydration", "toxicity", "thermal")


@dataclass(frozen=True, slots=True)
class Stress:
    starvation: float
    dehydration: float
    toxicity: float
    thermal: float


def calculate_stress(cell: ProtoCell, state: Physiology, temperature: float, cfg: PhysiologyConfig) -> Stress:
    genes = cell.genome
    optimum = cfg.optimum_min + genes.temperature_optimum * (cfg.optimum_max - cfg.optimum_min)
    tolerance = cfg.tolerance_min + genes.temperature_tolerance * (cfg.tolerance_max - cfg.tolerance_min)
    excess = max(0.0, abs(temperature - optimum) - tolerance)
    return Stress(max(0.0, 1 - state.energy_saturation / cfg.energy_threshold),
                  max(0.0, 1 - state.hydration_saturation / cfg.hydration_threshold),
                  state.toxicity_pressure, min(1.0, excess / cfg.thermal_span))


def survive(cell: ProtoCell, temperature: float, dt: float, cfg: PhysiologyConfig,
            metabolism: MetabolismConfig, ledger: Ledger) -> None:
    nonnegative(dt)
    if not cell.is_alive or not dt:
        return
    state = calculate_physiology(cell)
    stress = calculate_stress(cell, state, temperature, cfg)
    rates = (stress.starvation * cfg.starvation_damage, stress.dehydration * cfg.dehydration_damage,
             stress.toxicity * cfg.toxicity_damage, stress.thermal * cfg.thermal_damage)
    cell.age += dt
    cell.health = max(0.0, cell.health - dt * sum(rates))
    if not cell.is_alive:
        activity = cell.activity
        activity.death = "+".join(cause for cause, rate in zip(CAUSES, rates) if rate > 0)
        activity.speed = activity.conversion = activity.passive_release = activity.active_release = 0.0
        activity.active = False
        return
    if (cell.health < 100 and min(state.energy_saturation, state.hydration_saturation)
            >= metabolism.repair_threshold):
        p = cell.phenotype
        unit_cost = metabolism.repair_cost * p.natural_biomass / p.repair_efficiency
        healed = min(100 - cell.health, dt * metabolism.repair_rate, cell.energy / unit_cost)
        cost = min(cell.energy, healed * unit_cost)
        cell.energy -= cost
        cell.health += healed
        ledger.repair_cost += cost
