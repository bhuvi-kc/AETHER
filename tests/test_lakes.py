from dataclasses import replace

import numpy as np

from aether.environment.config import HydrologyConfig
from aether.environment.hydrology import calculate_hydrology
from aether.environment.lakes import build_lake_model
from aether.environment.presets import load_preset
from aether.environment.simulation import Environment
from aether.environment.terrain import Terrain
from aether.environment.world import generate_world


def test_basin_capacity_is_independent_of_available_water():
    bed = np.full((11, 11), 0.6)
    bed[3:8, 3:8] = 0.3
    bed[4:7, 4:7] = 0.1
    land = np.ones_like(bed, dtype=bool)
    terrain = Terrain(bed, np.hypot(*np.gradient(bed)), land, ~land)
    config = HydrologyConfig(lake_depth_scale=1, lake_seepage=0)
    hydro = calculate_hydrology(terrain, 0, config)
    model = build_lake_model(bed, hydro, config, 1)
    dry = np.zeros_like(bed)
    wet = np.full_like(bed, 2)
    state = model.initialize(dry, wet)
    assert model.capacity.size == 1 and model.capacity[0] > 0
    assert not state.volume.any()
    assert not model.depths(state).any()

    drizzle = np.where(hydro.lake_id > 0, 0.3, 0)
    model.step(state, drizzle, dry, 0.5, model.depths(state))
    assert 0 < state.volume[0] < model.capacity[0]
    assert 0 < np.count_nonzero(model.depths(state)) < model.footprint.size
    model.step(state, wet, dry, 100, model.depths(state))
    np.testing.assert_allclose(state.volume, model.capacity)
    assert state.overflow[0] > 0
    model.step(state, dry, wet, 100, model.depths(state))
    assert not state.volume.any()
    assert not state.overflow.any()
    np.testing.assert_array_equal(terrain.elevation, bed)


def test_overflow_reaches_downstream_lakes_before_leaving_the_map():
    cfg = replace(load_preset("mountainous"), width=128, height=112)
    world = generate_world(cfg)
    model = world.lakes
    assert (model.receiver >= 0).any()
    ranks = np.empty_like(model.order)
    ranks[model.order] = np.arange(model.order.size)
    donors = model.receiver >= 0
    assert (ranks[model.receiver[donors]] > ranks[donors]).all()

    shape = world.terrain.elevation.shape
    rain, evap = np.full(shape, 50.0), np.zeros(shape)
    state = model.initialize(rain, evap)
    state.volume[:] = model.capacity
    depths = model.depths(state)
    inflow, balance = model._weather_balance(rain, evap)
    area = np.bincount(model.basin, depths > 0, minlength=state.volume.size).clip(1)
    expected = ((inflow + balance * area) * model.cell_area / cfg.hydrology.lake_depth_scale).sum()
    model.step(state, rain, evap, 1, depths)
    np.testing.assert_allclose(state.overflow[~donors].sum(), expected)
    assert state.overflow[donors].sum() > 0


def test_arid_preset_exposes_dry_basins_and_water_state_is_deterministic():
    cfg = replace(load_preset("arid"), width=144, height=111)
    world = generate_world(cfg)
    assert world.lakes.footprint.size > (world.hydrology.lake_id > 0).sum()
    first, second = Environment(world, cfg), Environment(world, cfg)
    for _ in range(20):
        first.step()
        second.step()
    np.testing.assert_array_equal(first.lakes.volume, second.lakes.volume)
    assert ((first.lakes.volume >= 0) & (first.lakes.volume <= world.lakes.capacity)).all()
