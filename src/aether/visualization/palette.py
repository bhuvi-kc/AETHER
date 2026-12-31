"""Map geography fields to RGB pixels."""

from enum import Enum
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from aether.environment.resources import productivity
from aether.environment.world import World

if TYPE_CHECKING:
    from aether.environment.simulation import Environment


class ViewMode(Enum):
    TERRAIN = "Terrain"
    ELEVATION = "Elevation"
    SLOPE = "Slope"
    WATER = "Water"
    FLOW = "Flow"
    WATERSHED = "Watersheds"
    MOISTURE = "Soil moisture"
    LAKE_DEPTH = "Lake depth"
    TEMPERATURE = "Temperature"
    RAINFALL = "Rainfall"
    WIND = "Wind"
    SUNLIGHT = "Sunlight"
    HUMIDITY = "Humidity"
    EVAPORATION = "Evaporation"
    FERTILITY = "Soil fertility"
    NUTRIENTS = "Nutrients"
    PRODUCTIVITY = "Productivity"
    BIOME = "Biomes"
    WASTE = "Waste"


OCEAN_COLOR = (38, 86, 116)
LAKE_COLOR = (65, 152, 154)
RIVER_COLOR = (129, 211, 197)
TERRAIN_RIVER_COLOR = (100, 181, 174)
FLOW_COLORS = ((21, 31, 46), (44, 100, 117), (111, 190, 160), (255, 233, 168))
MOISTURE_COLORS = ((74, 47, 42), (161, 115, 76), (137, 169, 107), (57, 157, 145))
LAKE_COLORS = ((133, 206, 186), (65, 152, 154), (44, 99, 135), (30, 61, 105))
ELEVATION_COLORS = ((20, 27, 49), (41, 101, 124), (156, 178, 127), (252, 235, 189))
SLOPE_COLORS = ((24, 30, 46), (90, 66, 103), (201, 109, 87), (255, 229, 161))
BIOME_COLORS = ((25, 61, 87), (74, 160, 161), (90, 135, 128), (215, 172, 106),
                (188, 155, 93), (155, 168, 100), (72, 127, 82), (42, 118, 81),
                (65, 103, 91), (155, 157, 151), (151, 130, 115), (223, 232, 235))

ENVIRONMENT_RAMPS = {
    ViewMode.WASTE: ((0, .05, .65, 3), ((15, 26, 38), (75, 56, 112), (196, 86, 115), (255, 210, 130))),
    ViewMode.TEMPERATURE: ((-30, 0, 18, 38), ((57, 74, 138), (103, 169, 207), (230, 211, 129), (201, 68, 62))),
    ViewMode.RAINFALL: ((0, 1, 3, 7), ((47, 32, 44), (89, 83, 133), (73, 170, 181), (183, 240, 219))),
    ViewMode.WIND: ((0, 3, 8, 20), ((26, 38, 52), (71, 111, 133), (135, 179, 183), (245, 226, 173))),
    ViewMode.SUNLIGHT: ((0, .26, .58, 1), ((24, 28, 52), (97, 70, 108), (219, 133, 91), (255, 239, 168))),
    ViewMode.HUMIDITY: ((0, .35, .7, 1), ((62, 45, 53), (144, 105, 96), (81, 153, 165), (177, 233, 211))),
    ViewMode.EVAPORATION: ((0, 1, 3, 7), ((28, 45, 56), (115, 83, 137), (208, 106, 112), (249, 206, 132))),
    ViewMode.FERTILITY: ((0, .28, .66, 1), ((53, 37, 52), (150, 94, 72), (179, 177, 94), (127, 204, 138))),
    ViewMode.NUTRIENTS: ((0, .12, .38, 1), ((42, 32, 51), (109, 80, 126), (201, 135, 108), (249, 226, 153))),
    ViewMode.PRODUCTIVITY: ((0, .15, .45, 1), ((22, 32, 40), (62, 112, 87), (157, 190, 117), (235, 239, 162))),
}
DYNAMIC_MODES = {ViewMode.TEMPERATURE, ViewMode.RAINFALL, ViewMode.SUNLIGHT, ViewMode.HUMIDITY,
                 ViewMode.EVAPORATION, ViewMode.MOISTURE, ViewMode.NUTRIENTS, ViewMode.PRODUCTIVITY, ViewMode.WASTE}
LAKE_MODES = {ViewMode.TERRAIN, ViewMode.WATER, ViewMode.LAKE_DEPTH}


def _scale(values: NDArray) -> NDArray:
    return values / max(values.max(), np.finfo(float).eps)


def _ramp(values: NDArray, stops: tuple[float, ...], colors: tuple[tuple[int, ...], ...]) -> NDArray:
    return np.stack(
        [np.interp(values, stops, channel) for channel in zip(*colors)], axis=-1
    )


def map_pixels(world: World, sea_level: float, mode: ViewMode,
               environment: "Environment | None" = None) -> NDArray[np.uint8]:
    terrain = world.terrain
    water = environment.surface_water() if environment and mode in LAKE_MODES else world.hydrology
    elevation = terrain.elevation
    ocean = water.ocean
    lake = water.lake_id > 0
    stops = (0.0, 0.32, 0.66, 1.0)
    if mode in (ViewMode.TERRAIN, ViewMode.WATERSHED):
        dy, dx = np.gradient(elevation)
        light = 1 + 0.20 * np.tanh(34 * (dx + dy))
    if mode is ViewMode.TERRAIN:
        above_sea = (elevation - sea_level) / max(1 - sea_level, np.finfo(float).eps)
        depth = (sea_level - elevation) / max(sea_level, np.finfo(float).eps)
        land = _ramp(
            above_sea,
            (0.0, 0.045, 0.14, 0.39, 0.66, 0.84, 1.0),
            ((188, 167, 112), (152, 149, 91), (75, 116, 72), (46, 84, 62),
             (119, 111, 86), (166, 155, 140), (240, 237, 221)),
        )
        ocean_pixels = _ramp(depth, (0.0, 0.24, 0.66, 1.0),
                             ((76, 143, 132), (43, 108, 121), (24, 64, 93), (14, 39, 67)))
        lake_pixels = _ramp(water.lake_depth, (0.0, 0.012, 0.05, 0.16), LAKE_COLORS)
        habitat = np.array(BIOME_COLORS, dtype=float)[world.biomes]
        habitat[~world.soil.ground] = land[~world.soil.ground]
        height, width = elevation.shape
        habitat = ndimage.gaussian_filter(habitat, (max(0.7, height / 190), max(0.7, width / 190), 0))
        blend = np.clip(0.40 + 0.42 * above_sea / (above_sea + 0.13).clip(0.13), 0.12, 0.79)
        land += (habitat - land) * blend[:, :, None]
        pixels = np.where(ocean[:, :, None], ocean_pixels, land * light[:, :, None])
        pixels[lake] = lake_pixels[lake]
    elif mode is ViewMode.ELEVATION:
        pixels = _ramp(elevation, (0.0, 0.35, 0.68, 1.0), ELEVATION_COLORS)
    elif mode is ViewMode.SLOPE:
        pixels = _ramp(_scale(terrain.slope), (0.0, 0.28, 0.62, 1.0), SLOPE_COLORS)
    elif mode is ViewMode.WATER:
        pixels = np.where(ocean[:, :, None], OCEAN_COLOR, (151, 140, 105))
        pixels[lake] = LAKE_COLOR
    elif mode is ViewMode.FLOW:
        runoff = np.where(ocean, 0, water.accumulation)
        pixels = _ramp(_scale(np.log1p(runoff)), stops, FLOW_COLORS)
        pixels[ocean] = (16, 29, 42)
    elif mode is ViewMode.WATERSHED:
        # Stable outlet colors independent of basin size or traversal order.
        hashed = (water.watershed.astype(np.uint64) * 2654435761) % 2**32
        hue = hashed / 2**32
        pixels = _ramp(hue, (0, .16, .33, .50, .66, .83, 1),
                       ((188, 102, 96), (192, 151, 88), (124, 171, 108), (80, 155, 148),
                        (99, 132, 184), (157, 123, 177), (188, 102, 96)))
        pixels *= light[:, :, None]
        pixels[ocean] = (22, 46, 67)
    elif mode is ViewMode.MOISTURE:
        moisture = environment.resources.moisture if environment else water.soil_moisture
        pixels = _ramp(moisture, stops, MOISTURE_COLORS)
        pixels[ocean] = (19, 36, 54)
    elif mode is ViewMode.LAKE_DEPTH:
        pixels = _ramp(_scale(water.lake_depth), stops, LAKE_COLORS)
        pixels[~lake] = (38, 42, 43)
        pixels[ocean] = (19, 36, 54)
    elif mode is ViewMode.BIOME:
        pixels = np.array(BIOME_COLORS)[world.biomes]
    else:
        pixels = _environment_pixels(world, mode, environment)

    return np.rint(np.clip(pixels, 0, 255)).astype(np.uint8)


def _environment_pixels(world: World, mode: ViewMode, environment: "Environment | None") -> NDArray:
    normals = world.climate
    weather = environment.weather if environment else normals
    if mode is ViewMode.WIND:
        field = np.hypot(normals.wind_east, normals.wind_south)
    elif mode is ViewMode.FERTILITY:
        field = world.soil.fertility
    elif mode is ViewMode.WASTE:
        area = world.space.cell_area(world.soil.ground.shape)
        field = environment.waste / area if environment else np.zeros_like(world.soil.capacity)
    elif mode is ViewMode.NUTRIENTS:
        if environment:
            cell_area = world.space.cell_area(world.terrain.elevation.shape)
            density = environment.config.resources.carrying_capacity
            field = environment.resources.nutrients / ((density or 1) * cell_area)
        else:
            field = 0.35 * _scale(world.soil.capacity)
    elif mode is ViewMode.PRODUCTIVITY:
        field = (environment.resources.productivity if environment else
                 productivity(world.soil, normals.moisture, normals.temperature, normals.sunlight))
    else:
        field = getattr(weather, mode.name.lower())
    stops, colors = ENVIRONMENT_RAMPS[mode]
    if mode is ViewMode.WIND and environment:
        limit = wind_scale(environment)
        stops = (0, limit * 0.3, limit * 0.65, limit)
    pixels = _ramp(field, stops, colors)
    if mode is ViewMode.WIND:
        pixels[world.hydrology.ocean] *= 0.65
    if mode in (ViewMode.FERTILITY, ViewMode.NUTRIENTS, ViewMode.PRODUCTIVITY):
        pixels[~world.soil.ground] = (19, 36, 54)
    return pixels


def wind_scale(environment: "Environment") -> float:
    return max(1, environment.config.climate.wind_strength * 1.1)
