"""Terrestrial uptake, feasible conversions, waste transfers and maintenance."""
from math import fsum, ulp
from typing import TYPE_CHECKING

from .accounting import Ledger
from .cell import ProtoCell
from .excretion import excrete
from .physiology import WASTE_STORAGE_FACTOR, WasteAllocation, allocate_waste, calculate_physiology, nonnegative
from .settings import MetabolismConfig
from .survival import survive

if TYPE_CHECKING:
    from aether.environment.simulation import Environment

Tile = tuple[int, int]


def _soil_transfer(stock: float, amount: float) -> float:
    """Huge physical tiles can make a requested transfer smaller than one float increment."""
    quantum = ulp(stock)
    if quantum > 1e-12:
        return (amount // quantum) * quantum
    return amount


def store_waste(cell: ProtoCell, amount: float, env: "Environment", tile: Tile,
                ledger: Ledger) -> WasteAllocation:
    """Commit one allocation. Rejected waste remains the caller's responsibility."""
    plan = allocate_waste(cell, amount)
    cell.waste = plan.resulting_waste
    cell.nutrients = plan.resulting_nutrients
    ledger.produced_waste += plan.accepted_waste
    if plan.displaced_nutrients:
        stock = env.resources.nutrients
        room = max(0.0, float(env.world.soil.capacity[tile]) - float(stock[tile]))
        returned = _soil_transfer(float(stock[tile]), min(room, plan.displaced_nutrients))
        overflow = plan.displaced_nutrients - returned
        stock[tile] += returned
        env.overflow[tile] += overflow
        ledger.displaced += plan.displaced_nutrients
        ledger.returned += returned
        ledger.overflow += overflow
    return plan


def convert(cell: ProtoCell, env: "Environment", tile: Tile, dt: float, ledger: Ledger) -> None:
    """Bound extent before spending substrate. Only waste itself cannot be displaced."""
    nonnegative(dt)
    if not cell.is_alive or not dt:
        return
    cfg, p = env.config.metabolism, cell.phenotype
    yield_energy = cfg.energy_yield * p.energy_efficiency
    throughput = cfg.conversion_rate * p.natural_biomass * p.metabolism * p.uptake_efficiency
    extent = min(cell.nutrients, throughput * dt, max(0.0, p.energy_capacity - cell.energy) / yield_energy)
    if cfg.waste_yield:
        space = max(0.0, p.nutrient_capacity / WASTE_STORAGE_FACTOR - cell.waste)
        extent = min(extent, space / cfg.waste_yield)
    cell.activity.conversion = extent / dt
    if extent <= 0:
        return
    # Remove converted substrate first. Only the *net* expansion can displace nutrients.
    cell.nutrients -= extent
    if cfg.waste_yield:
        plan = store_waste(cell, min(space, extent * cfg.waste_yield), env, tile, ledger)
        if plan.rejected_waste:
            raise ArithmeticError("Waste exceeded preflight limit")
    energy = min(p.energy_capacity - cell.energy, extent * yield_energy)
    cell.energy += energy
    ledger.consumed += extent
    ledger.produced_energy += energy


def exchange_water(cell: ProtoCell, availability: float, temperature: float, dt: float,
                   cfg: MetabolismConfig, ledger: Ledger) -> None:
    if not cell.is_alive or not dt:
        return
    p = cell.phenotype
    uptake = min(max(0.0, p.water_capacity - cell.hydration),
                 cfg.water_uptake * p.exchange_potential * availability * dt)
    cell.hydration += uptake
    heat = max(0.25, 1 + (temperature - 20) / 40)
    loss = min(cell.hydration, cfg.water_loss * p.exchange_potential * (1 - availability) * heat * dt)
    cell.hydration -= loss
    ledger.water_in += uptake
    ledger.water_out += loss


def share_nutrients(cells: list[ProtoCell], env: "Environment", tile: Tile, dt: float,
                    ledger: Ledger) -> None:
    """Simultaneous proportional rationing. Returns are available next substep."""
    stock = env.resources.nutrients
    supply = float(stock[tile])
    requests = []
    for cell in cells:
        p = cell.phenotype
        free = calculate_physiology(cell).free_storage
        requests.append(min(free, env.config.metabolism.nutrient_uptake * p.exchange_potential
                            * p.uptake_efficiency * dt))
    demand = fsum(requests)
    if not demand:
        return
    dy, dx = env.spacing
    accessible = min(supply, env.config.metabolism.soil_release * dx * dy * dt)
    withdrawal = _soil_transfer(supply, min(accessible, demand))
    if demand > accessible and sum(r > 0 for r in requests) > 1:
        ledger.contested_tiles += 1
    fraction = withdrawal / demand
    stock[tile] = supply - withdrawal
    ledger.withdrawn += withdrawal
    for cell, request in zip(cells, requests):
        cell.nutrients += request * fraction


def metabolize_tile(cells: list[ProtoCell], env: "Environment", tile: Tile, dt: float,
                    ledger: Ledger) -> None:
    """All residents see the same starting stock and external waste concentration."""
    cfg = env.config
    rates = cfg.metabolism
    temperature = float(env.weather.temperature[tile])
    available = 0.0
    if env.terrestrial(tile):
        share_nutrients(cells, env, tile, dt, ledger)
        # Soil moisture already includes delayed freshwater proximity.
        available = float(env.resources.moisture[tile])
    dy, dx = env.spacing
    external = float(env.waste[tile]) / (dx * dy)
    release = 0.0
    for cell in cells:
        exchange_water(cell, available, temperature, dt, rates, ledger)
        convert(cell, env, tile, dt, ledger)
        release += excrete(cell, external, dt, cfg.excretion, ledger)
        p = cell.phenotype
        cost = min(cell.energy, rates.maintenance * p.natural_biomass * p.metabolism * dt)
        cell.energy -= cost
        ledger.maintenance += cost
        survive(cell, temperature, dt, cfg.physiology, rates, ledger)
    env.waste[tile] += release
