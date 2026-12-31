"""Build the terrain and its derived hydrology as a single world."""

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from .biomes import classify_biomes
from .climate import Climate, climate_runoff, estimate_climate
from .config import WorldConfig
from .hydrology import Hydrology, calculate_hydrology, classify_ocean, freshwater_moisture
from .lakes import LakeModel, build_lake_model
from .resources import Soil, derive_soil
from .space import Space
from .terrain import Terrain, generate_terrain


@dataclass(frozen=True, slots=True)
class World:
    terrain: Terrain
    hydrology: Hydrology
    climate: Climate
    soil: Soil
    biomes: NDArray[np.uint8]
    lakes: LakeModel
    space: Space
    config: WorldConfig


def generate_world(config: WorldConfig) -> World:
    terrain = generate_terrain(config)
    ocean = classify_ocean(terrain)
    climate = estimate_climate(terrain, ocean, config.sea_level, config.climate)
    runoff = climate_runoff(climate) if config.climate.runoff_mode == "climate" else None
    spacing = config.space.grid_spacing(terrain.elevation.shape)
    cell_area = config.space.cell_area(terrain.elevation.shape)
    hydrology = calculate_hydrology(terrain, config.sea_level, config.hydrology,
                                    cell_area=cell_area, ocean=ocean, runoff=runoff, estimate_moisture=False,
                                    spacing=spacing)
    lakes = build_lake_model(terrain.elevation, hydrology, config.hydrology, cell_area)
    initial = lakes.initialize(climate.rainfall, climate.evaporation)
    lake_id, lake_depth = lakes.maps(lakes.depths(initial))
    river = hydrology.channel & (lake_id == 0)
    moisture = freshwater_moisture(terrain, ocean, (lake_id > 0) | river, config.hydrology, spacing)
    hydrology = replace(hydrology, lake_id=lake_id, lake_depth=lake_depth, soil_moisture=moisture, river=river)
    soil = derive_soil(terrain, hydrology, climate, config.resources, cell_area)
    biomes = classify_biomes(terrain, hydrology, climate, soil, config.sea_level, config.biomes)
    return World(terrain, hydrology, climate, soil, biomes, lakes, config.space, config)
