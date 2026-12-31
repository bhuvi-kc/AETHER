from dataclasses import replace

import numpy as np
import pytest

from aether.environment.climate import estimate_climate
from aether.environment.config import WorldConfig
from aether.environment.hydrology import calculate_hydrology, freshwater_moisture
from aether.environment.resources import _diffuse, derive_soil
from aether.environment.space import Space
from aether.environment.terrain import Terrain, generate_terrain


def test_density_integrates_to_same_capacity_for_a_uniform_domain():
    config = WorldConfig(space=Space(100, 60), hydrology=replace(WorldConfig().hydrology, river_threshold=10**9))
    capacity = []
    for shape in ((20, 25), (40, 50), (80, 100)):
        height = np.full(shape, 0.5)
        land = np.ones(shape, dtype=bool)
        terrain = Terrain(height, np.zeros(shape), land, ~land)
        hydro = calculate_hydrology(terrain, 0.4, config.hydrology)
        climate = estimate_climate(terrain, hydro.ocean, 0.4, config.climate)
        climate = replace(climate, moisture=np.full(shape, 0.42))
        soil = derive_soil(terrain, hydro, climate, config.resources, config.space.cell_area(shape))
        capacity.append(soil.capacity.sum(dtype=np.float64))
    assert capacity[0] == pytest.approx(capacity[1], rel=1e-6)
    assert capacity[1] == pytest.approx(capacity[2], rel=1e-6)


def test_slope_distance_and_diffusion_use_physical_axis_spacing():
    config = WorldConfig(width=44, height=31)
    terrain = generate_terrain(config)
    stretched = generate_terrain(replace(config, space=Space(1024, 1024)))
    np.testing.assert_array_equal(terrain.elevation, stretched.elevation)
    np.testing.assert_allclose(terrain.slope, stretched.slope * 2)

    shape = (7, 7)
    fresh = np.zeros(shape, dtype=bool)
    fresh[3, 3] = True
    terrain = Terrain(np.zeros(shape), np.zeros(shape), ~fresh, np.zeros(shape, dtype=bool))
    moisture = freshwater_moisture(terrain, terrain.water, fresh, config.hydrology, (3, 1))
    assert moisture[3, 4] > moisture[4, 3]
    assert moisture[3, 6] == pytest.approx(moisture[4, 3])

    stock = fresh.astype(np.float64)
    _diffuse(stock, np.ones(shape), 0.1, 0.1, (3, 1))
    assert stock[3, 4] == pytest.approx(stock[4, 3] * 9)
    assert stock.sum() == pytest.approx(1)
