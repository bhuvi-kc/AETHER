from dataclasses import fields, replace

import numpy as np
import pytest

from aether.environment.config import HydrologyConfig, WorldConfig
from aether.environment.hydrology import calculate_hydrology
from aether.environment.terrain import Terrain, generate_terrain
from aether.environment.world import generate_world


def _terrain(elevation, sea_level=0.0, slope=None):
    elevation = np.asarray(elevation, dtype=float)
    water = elevation <= sea_level
    if slope is None:
        slope = np.hypot(*np.gradient(elevation))
    return Terrain(elevation, slope, ~water, water)


def _bowl():
    elevation = np.full((9, 9), 0.9)
    elevation[[0, -1], :] = 0.1
    elevation[:, [0, -1]] = 0.1
    elevation[3:6, 3:6] = 0.2
    elevation[3, 3] = 0.54
    elevation[4, 1:3] = (0.4, 0.55)
    return elevation


def test_ocean_connects_to_the_edge_including_diagonal_steps():
    elevation = np.full((7, 7), 0.9)
    elevation[0, 0] = elevation[1, 1] = elevation[4, 4] = 0.1
    sea_level = 0.3
    water = calculate_hydrology(_terrain(elevation, sea_level), sea_level, HydrologyConfig())

    assert water.ocean.sum() == 2
    assert water.ocean[0, 0] and water.ocean[1, 1] and not water.ocean[4, 4]
    assert water.conditioned_elevation[1, 1] == sea_level
    assert water.lake_id[4, 4] > 0
    assert water.lake_depth[4, 4] == pytest.approx(0.8)


def test_priority_flood_fills_to_lowest_spill_and_retains_shallow_shores():
    original = _bowl()
    terrain = _terrain(original)
    settings = HydrologyConfig(lake_min_depth=0.1)
    water = calculate_hydrology(terrain, 0, settings)

    np.testing.assert_array_equal(terrain.elevation, original)
    np.testing.assert_allclose(water.conditioned_elevation[3:6, 3:6], 0.55)
    assert water.conditioned_elevation[4, 1] == 0.4
    assert water.lake_depth[4, 4] == pytest.approx(0.35)
    assert water.lake_depth[3, 3] == pytest.approx(0.01)
    assert water.lake_id[3, 3] == water.lake_id[4, 4] > 0
    drained = calculate_hydrology(terrain, 0, replace(settings, lake_min_depth=0.36))
    assert not drained.lake_id.any()
    np.testing.assert_array_equal(water.conditioned_elevation, drained.conditioned_elevation)

    for y, x in np.argwhere(water.lake_id > 0):
        target = y * original.shape[1] + x
        visited = set()
        while target >= 0:
            assert target not in visited
            visited.add(target)
            target = water.downstream.flat[target]
        assert 4 * original.shape[1] + 2 in visited


@pytest.mark.parametrize("diagonal,column", [(0.60, 1), (0.50, 0)])
def test_d8_uses_diagonal_distance(diagonal, column):
    terrain = _terrain([[diagonal, 0.65, 0.98], [0.98, 0.9, 0.98], [0.98, 0.98, 0.98]])
    water = calculate_hydrology(terrain, 0, HydrologyConfig())
    assert water.downstream[1, 1] == column


def test_two_tributaries_merge_and_carry_runoff_downstream():
    elevation = np.full((5, 5), 0.99)
    elevation[1, [1, 3]] = 0.7
    elevation[2:, 2] = [0.4, 0.2, 0.0]
    water = calculate_hydrology(_terrain(elevation), 0, HydrologyConfig(river_threshold=2))

    assert water.downstream[1, 1] == water.downstream[1, 3] == 12
    assert water.downstream[2, 2] == 17
    assert water.downstream[3, 2] == 22
    assert water.accumulation[2, 2] >= 1 + water.accumulation[1, 1] + water.accumulation[1, 3]
    assert water.accumulation[4, 2] == 20
    # Four high corners can drain out of the open map independently of the channel.
    assert water.accumulation[water.downstream < 0].sum() == 24
    assert water.river[2:4, 2].all()
    assert not water.river[4, 2]
    assert water.watershed[1, 1] == water.watershed[1, 3] == water.watershed[4, 2] == 23


@pytest.mark.parametrize("seed,sea_level,island", [(42, 0.4, True), (17, 0.26, False), (8, 0.65, True)])
def test_generated_network_conserves_runoff_and_labels_outlets(seed, sea_level, island):
    config = WorldConfig(width=111, height=83, seed=seed, sea_level=sea_level, island=island)
    world = generate_world(config)
    water = world.hydrology
    terrain = generate_terrain(config)
    np.testing.assert_array_equal(world.terrain.elevation, terrain.elevation)
    downstream = water.downstream.ravel()
    donors = downstream >= 0
    receivers = downstream[donors]
    runoff = water.accumulation.ravel()
    watershed = water.watershed.ravel()
    expected = water.local_runoff.copy().ravel()
    np.add.at(expected, receivers, runoff[donors])
    np.testing.assert_allclose(runoff, expected)
    assert runoff[~donors].sum() == pytest.approx(water.local_runoff.sum())
    np.testing.assert_array_equal(watershed[donors], watershed[receivers])
    np.testing.assert_array_equal(watershed[~donors], np.flatnonzero(~donors) + 1)
    level = water.conditioned_elevation.ravel()
    assert (level[donors] >= level[receivers]).all()
    donor_y, donor_x = np.divmod(np.flatnonzero(donors), config.width)
    receiver_y, receiver_x = np.divmod(receivers, config.width)
    assert (np.maximum(abs(donor_y - receiver_y), abs(donor_x - receiver_x)) == 1).all()
    assert (~donors[water.ocean.ravel()]).all()
    assert not (water.ocean & (water.river | (water.lake_id > 0))).any()
    dry_receivers = ~water.ocean.ravel()[receivers] & (water.lake_id.ravel()[receivers] == 0)
    upstream_river = water.river.ravel()[donors]
    assert water.river.ravel()[receivers[upstream_river & dry_receivers]].all()


@pytest.mark.parametrize("sea_level", [0.0, 1.0])
def test_entirely_flat_land_or_ocean(sea_level):
    elevation = np.full((10, 13), 0.5)
    water = calculate_hydrology(_terrain(elevation, sea_level), sea_level, HydrologyConfig())
    assert water.ocean.all() == (sea_level == 1)
    assert not water.lake_id.any()
    assert water.accumulation[water.downstream < 0].sum() == (0 if sea_level else elevation.size)
    assert ((water.soil_moisture >= 0) & (water.soil_moisture <= 1)).all()


def test_moisture_responds_to_freshwater_distance_and_slope():
    elevation = _bowl()
    slope = np.zeros_like(elevation)
    slope[6, 4] = 0.1
    settings = HydrologyConfig(moisture_distance=2.0)
    terrain = _terrain(elevation, slope=slope)
    water = calculate_hydrology(terrain, 0, settings)
    assert water.soil_moisture[4, 4] == 1
    assert water.soil_moisture[2, 4] > water.soil_moisture[1, 4] > water.soil_moisture[0, 4]
    assert water.soil_moisture[2, 4] > water.soil_moisture[6, 4]
    wider = calculate_hydrology(terrain, 0, replace(settings, moisture_distance=4))
    assert wider.soil_moisture[0, 4] > water.soil_moisture[0, 4]


def test_same_configuration_reproduces_every_hydrology_field():
    config = WorldConfig(width=103, height=78, hydrology=HydrologyConfig(river_threshold=15))
    first = generate_world(config).hydrology
    second = generate_world(config).hydrology
    for field in fields(first):
        np.testing.assert_array_equal(getattr(first, field.name), getattr(second, field.name))
    assert first.river.any()
    no_rivers = generate_world(replace(config, hydrology=HydrologyConfig(river_threshold=100_000)))
    assert not no_rivers.hydrology.river.any()
    np.testing.assert_array_equal(first.accumulation, no_rivers.hydrology.accumulation)


def test_hydrology_config_loads_from_toml_and_defaults_when_omitted(tmp_path):
    path = tmp_path / "world.toml"
    path.write_text("[world]\nwidth = 100\n", encoding="utf-8")
    assert WorldConfig.from_toml(path).hydrology == HydrologyConfig()
    path.write_text("[world]\nwidth = 100\n[hydrology]\nriver_threshold = 12\n", encoding="utf-8")
    assert WorldConfig.from_toml(path).hydrology == HydrologyConfig(river_threshold=12)


@pytest.mark.parametrize("settings", [{"river_threshold": 0}, {"lake_min_depth": 1.2},
                                      {"moisture_distance": float("inf")}, {"moisture_slope_scale": 0}])
def test_invalid_hydrology_settings_are_rejected(settings):
    with pytest.raises(ValueError, match=next(iter(settings))):
        HydrologyConfig(**settings)


def test_channel_threshold_tracks_reference_area_or_exact_cells():
    base = WorldConfig(width=128, height=256)
    coarse = generate_world(base).hydrology
    fine = generate_world(replace(base, width=256, height=256)).hydrology
    assert coarse.channel_threshold == pytest.approx(220 / 8)
    assert fine.channel_threshold == pytest.approx(220 / 4)
    fixed = generate_world(replace(base, hydrology=HydrologyConfig(scale_river_threshold=False))).hydrology
    assert fixed.channel_threshold == 220
    np.testing.assert_array_equal(fixed.accumulation, coarse.accumulation)
    assert (coarse.river | ~fixed.river).all()
