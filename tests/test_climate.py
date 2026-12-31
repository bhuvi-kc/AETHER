from dataclasses import fields, replace

import numpy as np
import pytest

from aether.environment.climate import estimate_climate
from aether.environment.config import WorldConfig
from aether.environment.settings import ClimateConfig
from aether.environment.terrain import Terrain
from aether.environment.world import generate_world


def _climate(elevation, config=ClimateConfig(), ocean=None):
    if ocean is None:
        ocean = np.zeros(elevation.shape, dtype=bool)
    terrain = Terrain(elevation, np.hypot(*np.gradient(elevation)), ~ocean, ocean)
    return estimate_climate(terrain, ocean, 0.0, config)


def test_latitude_altitude_and_maritime_temperature():
    flat = np.zeros((65, 93))
    climate = _climate(flat)
    assert climate.temperature[32, 40] > climate.temperature[0, 40]
    assert climate.sunlight[32, 40] > climate.sunlight[0, 40]
    assert climate.evaporation[32, 40] > climate.evaporation[0, 40]
    assert _climate(flat + 0.4).temperature[32, 40] < climate.temperature[32, 40]
    ocean = flat.astype(bool)
    ocean[:, :10] = True
    coastal = _climate(flat, ocean=ocean)
    assert coastal.temperature[32, 10] < coastal.temperature[32, 80]
    assert coastal.temperature[0, 10] > coastal.temperature[0, 80]


def test_ridge_creates_windward_rain_and_reverses_shadow_with_wind():
    x = np.linspace(-1, 1, 181)
    ridge = np.tile(np.exp(-((x / 0.18) ** 2)) * 0.7, (73, 1))
    east = _climate(ridge, ClimateConfig(wind_direction=90, wind_strength=12))
    west = _climate(ridge, ClimateConfig(wind_direction=270, wind_strength=12))
    calm = _climate(ridge, ClimateConfig(wind_direction=90, wind_strength=0))
    assert east.rainfall[36, 78] > calm.rainfall[36, 78] > east.rainfall[36, 104]
    assert west.rainfall[36, 104] > west.rainfall[36, 78]
    assert (east.wind_east > 0).all() and (west.wind_east < 0).all()


@pytest.mark.parametrize("sea_level", [0, 0.40, 1])
def test_climate_is_deterministic_and_finite_on_rectangular_and_extreme_worlds(sea_level):
    config = WorldConfig(width=83, height=45, seed=121, sea_level=sea_level)
    world = generate_world(config)
    same = generate_world(config)
    for field in fields(world.climate):
        a, b = getattr(world.climate, field.name), getattr(same.climate, field.name)
        assert a.shape == (45, 83) and np.isfinite(a).all()
        np.testing.assert_array_equal(a, b)
    for a in (world.climate.sunlight, world.climate.humidity, world.climate.moisture):
        assert ((a >= 0) & (a <= 1)).all()


def test_weighted_runoff_conserves_local_inputs_and_preserves_drainage():
    cfg = WorldConfig(width=117, height=81)
    uniform = generate_world(replace(cfg, climate=ClimateConfig(runoff_mode="uniform"))).hydrology
    weighted = generate_world(cfg).hydrology
    np.testing.assert_array_equal(weighted.downstream, uniform.downstream)
    np.testing.assert_array_equal(weighted.lake_id, uniform.lake_id)
    assert weighted.local_runoff[~weighted.ocean].std() > 0
    assert uniform.local_runoff[~uniform.ocean].min() == 1
    assert weighted.accumulation[weighted.downstream < 0].sum() == pytest.approx(weighted.local_runoff.sum())
    dry = generate_world(replace(cfg, climate=ClimateConfig(runoff_mode="climate", baseline_precipitation=0))).hydrology
    assert not dry.accumulation.any() and not dry.river.any()
