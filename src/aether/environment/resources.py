"""Static soil properties and bounded, dynamic environmental stocks."""

from dataclasses import dataclass
from math import expm1

import numpy as np
from numpy.typing import NDArray

from .climate import Climate
from .hydrology import Hydrology
from .settings import ResourceConfig
from .terrain import Terrain


@dataclass(frozen=True, slots=True)
class Soil:
    fertility: NDArray[np.float32]
    retention: NDArray[np.float32]
    capacity: NDArray[np.float32]
    ground: NDArray[np.bool_]


@dataclass(slots=True)
class Resources:
    moisture: NDArray[np.float32]
    nutrients: NDArray[np.float32]
    productivity: NDArray[np.float32]


def derive_soil(terrain: Terrain, water: Hydrology, climate: Climate, config: ResourceConfig,
                cell_area: float) -> Soil:
    ground = ~(water.ocean | (water.lake_id > 0) | water.river)
    stability = 1 / (1 + terrain.slope / 0.016)
    retention = np.where(ground, 0.24 + 0.66 * stability, 0.0)
    wetness = 0.50 * climate.moisture + 0.50 * water.soil_moisture
    fertile_wetness = np.exp(-((wetness - 0.62) / 0.43) ** 2)
    fertility = np.where(ground, (0.18 + 0.82 * stability) * (0.24 + 0.76 * fertile_wetness), 0)
    fertility = fertility.astype(np.float32)
    return Soil(fertility, retention.astype(np.float32), (config.carrying_capacity * cell_area) * fertility, ground)


def moisture_target(soil: Soil, freshwater: NDArray, rainfall: NDArray, evaporation: NDArray) -> NDArray:
    balance = rainfall / (rainfall + evaporation + 0.7)
    estimate = (0.70 * balance + 0.30 * freshwater) * (0.62 + 0.42 * soil.retention)
    return np.where(soil.ground, np.clip(estimate, 0, 1), freshwater)


def productivity(soil: Soil, moisture: NDArray, temperature: NDArray, sunlight: NDArray) -> NDArray:
    if not sunlight.any():
        return np.zeros_like(soil.fertility)
    warmth = np.exp(-((temperature - 22) / 17) ** 2) * np.clip((temperature + 8) / 13, 0, 1)
    water = np.clip(moisture / 0.48, 0, 1) * (1 - 0.48 * np.clip((moisture - 0.72) / 0.28, 0, 1))
    return soil.fertility * warmth * water * sunlight


def initialize_resources(soil: Soil, hydrology: Hydrology, climate: Climate, config: ResourceConfig) -> Resources:
    moisture = moisture_target(soil, hydrology.soil_moisture, climate.rainfall, climate.evaporation)
    production = productivity(soil, moisture, climate.temperature, climate.sunlight)
    return Resources(moisture.astype(np.float32), soil.capacity * config.initial_stock, production.astype(np.float32))


def _diffuse(stock: NDArray, capacity: NDArray, rate: float, days: float,
             spacing: tuple[float, float] = (1.0, 1.0)) -> None:
    if rate == 0:
        return
    fraction = np.divide(stock, capacity, out=np.zeros_like(stock), where=capacity > 0)
    row_rate, col_rate = (rate / distance**2 for distance in spacing)
    total_rate = row_rate + col_rate
    weight = -expm1(-2 * total_rate * days) / (2 * total_rate)
    # Each shared edge exchanges the same quantity in both directions. Using the
    # smaller capacity keeps every cell within bounds even at very large rates.
    for a, b, axis_rate in (((slice(None, -1), slice(None)), (slice(1, None), slice(None)), row_rate),
                            ((slice(None), slice(None, -1)), (slice(None), slice(1, None)), col_rate)):
        flux = (weight * axis_rate) * np.minimum(capacity[a], capacity[b]) * (fraction[b] - fraction[a])
        stock[a] += flux
        stock[b] -= flux


def update_resources(state: Resources, soil: Soil, freshwater: NDArray, config: ResourceConfig,
                     temperature: NDArray, sunlight: NDArray, rainfall: NDArray, evaporation: NDArray,
                     days: float, *, submerged: NDArray | None = None,
                     spacing: tuple[float, float] = (1.0, 1.0)) -> None:
    target = moisture_target(soil, freshwater, rainfall, evaporation)
    state.moisture += (target - state.moisture) * -expm1(-config.moisture_response * days)
    state.productivity = productivity(soil, state.moisture, temperature, sunlight)
    if submerged is not None:
        state.moisture[submerged] = 1.0
        state.productivity[submerged] = 0.0
    if days == 0:
        return
    if config.regeneration_rate and sunlight.any():
        state.nutrients += (soil.capacity - state.nutrients) * -np.expm1(-config.regeneration_rate * days * state.productivity)
    _diffuse(state.nutrients, soil.capacity, config.diffusion_rate, days, spacing)
    np.clip(state.nutrients, 0, soil.capacity, out=state.nutrients)
