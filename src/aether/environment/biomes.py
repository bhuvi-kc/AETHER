"""Potential habitat classes derived from environmental fields."""

from enum import IntEnum

import numpy as np
from numpy.typing import NDArray

from .climate import Climate
from .hydrology import Hydrology
from .resources import Soil
from .settings import BiomeConfig
from .terrain import Terrain


class Biome(IntEnum):
    OCEAN = 0
    FRESHWATER = 1
    WETLAND = 2
    DESERT = 3
    SEMI_ARID = 4
    GRASSLAND = 5
    TEMPERATE = 6
    TROPICAL = 7
    BOREAL = 8
    TUNDRA = 9
    ALPINE = 10
    ICE = 11


BIOME_NAMES = ("Ocean", "Freshwater", "Wetland", "Desert", "Semi-arid", "Grassland", "Temperate forest",
               "Tropical forest", "Boreal", "Tundra", "Alpine", "Permanent ice / snow")


def classify_biomes(terrain: Terrain, water: Hydrology, climate: Climate, soil: Soil,
                    sea_level: float, config: BiomeConfig) -> NDArray[np.uint8]:
    temp = climate.temperature
    aridity = climate.rainfall / (climate.evaporation + 0.8) * (0.8 + 0.2 * soil.fertility)
    wetness = 0.58 * water.soil_moisture + 0.42 * climate.moisture

    # Order is precedence: water, thermal extremes, wet ground, then moisture bands.
    conditions = (
        water.ocean, (water.lake_id > 0) | water.river,
        temp <= config.ice_temperature,
        (terrain.elevation - sea_level >= config.alpine_height) & (temp <= config.alpine_temperature),
        temp <= config.tundra_temperature,
        (wetness >= config.wetland_moisture) & (terrain.slope <= config.wetland_slope),
        aridity < config.desert_aridity, aridity < config.semi_arid_limit,
        aridity < config.grassland_aridity,
        temp >= config.tropical_temperature, temp <= config.boreal_temperature,
    )
    classes = (Biome.OCEAN, Biome.FRESHWATER, Biome.ICE, Biome.ALPINE, Biome.TUNDRA, Biome.WETLAND,
               Biome.DESERT, Biome.SEMI_ARID, Biome.GRASSLAND, Biome.TROPICAL, Biome.BOREAL)
    return np.select(conditions, classes, default=Biome.TEMPERATE).astype(np.uint8)
