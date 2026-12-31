"""Seeded normalized elevation and physical slopes on a rectangular grid."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .config import WorldConfig


@dataclass(frozen=True, slots=True)
class Terrain:
    """Geography fields indexed as [y, x]."""

    elevation: NDArray[np.float64]
    slope: NDArray[np.float64]
    land: NDArray[np.bool_]
    water: NDArray[np.bool_]


def _lattice_axis(size: int, frequency: float) -> tuple[NDArray, NDArray]:
    position = np.linspace(0, frequency, size)
    index = position.astype(np.intp)
    fraction = position - index
    # Quintic smoothing makes adjacent lattice cells meet smoothly.
    weight = fraction**3 * (fraction * (fraction * 6 - 15) + 10)
    return index, weight


def _value_noise(
    rng: np.random.Generator, width: int, height: int, frequency: float
) -> NDArray[np.float64]:
    x, x_weight = _lattice_axis(width, min(frequency, width - 1))
    y, y_weight = _lattice_axis(height, min(frequency, height - 1))
    lattice = rng.uniform(-1, 1, size=(y[-1] + 2, x[-1] + 2))
    along_x = lattice[:, x] * (1 - x_weight) + lattice[:, x + 1] * x_weight
    return along_x[y, :] * (1 - y_weight[:, None]) + along_x[y + 1, :] * y_weight[:, None]


def generate_terrain(config: WorldConfig) -> Terrain:
    rng = np.random.default_rng(config.seed)
    elevation = np.zeros((config.height, config.width))
    frequency = 4.0
    amplitude = 1.0
    amplitude_sum = 0.0
    grid_limit = max(config.width, config.height) - 1

    for _ in range(config.octaves):
        elevation += amplitude * _value_noise(rng, config.width, config.height, frequency)
        amplitude_sum += amplitude
        amplitude *= config.persistence
        if frequency >= grid_limit or amplitude == 0:
            break
        frequency = min(frequency * config.lacunarity, grid_limit)

    elevation /= amplitude_sum
    if config.island:
        x = np.linspace(-1, 1, config.width)
        y = np.linspace(-1, 1, config.height)
        edge_distance = np.clip(np.hypot(x, y[:, None]), 0, 1)
        elevation -= 1.4 * edge_distance**3

    elevation -= elevation.min()
    span = elevation.max()
    if span > 0:
        elevation /= span

    dy, dx = np.gradient(elevation, *config.space.grid_spacing(elevation.shape))
    slope = np.hypot(dx, dy)
    water = elevation <= config.sea_level
    return Terrain(elevation=elevation, slope=slope, land=~water, water=water)
