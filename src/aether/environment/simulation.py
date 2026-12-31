"""Fixed-step environmental and biological updates over precomputed world fields."""

from dataclasses import replace

import numpy as np

from aether.organisms.accounting import Ledger
from aether.organisms.biology import advance_biology
from aether.organisms.cell import ProtoCell
from aether.organisms.population import generate_population

from .config import WorldConfig
from .hydrology import Hydrology, freshwater_moisture
from .resources import initialize_resources, update_resources
from .seasons import WeatherDrivers
from .world import World, generate_world


class Environment:
    @classmethod
    def founded(cls, config: WorldConfig) -> "Environment":
        """Generate a world and attach its seeded founders to the clock."""
        world = generate_world(config)
        cells = generate_population(world.soil.ground, world.space, config.seed,
                                    config.biology.initial_population, config.genetics.diversity)
        return cls(world, config, cells)

    def __init__(self, world: World, config: WorldConfig, population: list[ProtoCell] | None = None) -> None:
        self.population = population if population is not None else []
        self.biological_hours = 0.0
        self.ledger = Ledger()
        self.waste = np.zeros_like(world.soil.capacity, dtype=np.float64)
        self.overflow = np.zeros_like(self.waste)
        self.world = world
        self.config = config
        self.spacing = world.space.grid_spacing(world.terrain.elevation.shape)
        self.tick = 0
        self.paused = True
        self.speed = config.clock.initial_speed
        self._credit = 0.0
        self.step_days = config.clock.tick_hours / config.clock.day_hours
        self.start_days = config.clock.initial_day + config.clock.initial_hour / config.clock.day_hours
        self.drivers = WeatherDrivers.from_climate(world.climate, config.clock)
        self.freshwater = world.hydrology.soil_moisture.astype(np.float32)
        self.lakes = world.lakes.initialize(world.climate.rainfall, world.climate.evaporation)
        self._lake_depths = world.lakes.depths(self.lakes)
        self.lake_id = world.hydrology.lake_id.copy()
        self.lake_depth = world.hydrology.lake_depth.copy()
        self.moisture_lake_mask = self._lake_depths > 0
        self.lake_revision = 0
        self._visible_depths = self._lake_depths.copy()
        self.weather = self.drivers.at(config.climate, config.clock, self.days)
        self.resources = initialize_resources(world.soil, world.hydrology, world.climate, config.resources)
        # Float64 stock resolves fractional cell transfers on ordinary soil tiles.
        self.resources.nutrients = self.resources.nutrients.astype(np.float64)
        self._update_resources(0)

    @property
    def days(self) -> float:
        return self.start_days + self.tick * self.step_days

    @property
    def hour(self) -> float:
        return (self.days % 1) * self.config.clock.day_hours

    @property
    def season(self) -> str:
        if not self.config.clock.seasons:
            return "Fixed season"
        year = self.config.clock.year_days
        return ("N. spring", "N. summer", "N. autumn", "N. winter")[int((self.days % year) * 4 / year)]

    def terrestrial(self, tile: tuple[int, int]) -> bool:
        """Static soil excludes ocean, channels and initial lake beds. Rising lakes also block it."""
        return bool(self.world.soil.ground[tile] and not self.lake_id[tile])

    def step(self) -> None:
        self.step_environment()
        self.ledger = advance_biology(self)

    def step_environment(self) -> None:
        """Abiotic phase, exposed separately for balance checks and timing."""
        self.tick += 1
        self.weather = self.drivers.at(self.config.climate, self.config.clock, self.days)
        self._update_lakes()
        self._update_resources(self.step_days)

    def _update_lakes(self) -> None:
        model = self.world.lakes
        if not self.lakes.volume.size:
            return
        model.step(self.lakes, self.weather.rainfall, self.weather.evaporation, self.step_days, self._lake_depths)
        self._lake_depths = model.depths(self.lakes)
        wet = self._lake_depths > 0
        self.lake_depth.flat[model.footprint] = self._lake_depths
        self.lake_id.flat[model.footprint] = np.where(wet, model.basin + 1, 0)
        if np.any(wet != (self._visible_depths > 0)) or np.any(abs(self._visible_depths - self._lake_depths) > 0.0005):
            self.lake_revision += 1
            self._visible_depths = self._lake_depths.copy()
        if self.tick % 6 == 0 and not np.array_equal(wet, self.moisture_lake_mask):
            self.moisture_lake_mask = wet
            self.refresh_freshwater()

    def refresh_freshwater(self) -> None:
        """Rebuild proximity using the wet footprint from the latest refresh tick."""
        water = self.world.hydrology
        wet = water.channel.copy()
        wet.flat[self.world.lakes.footprint[self.moisture_lake_mask]] = True
        self.freshwater = freshwater_moisture(self.world.terrain, water.ocean, wet,
                                             self.config.hydrology, self.spacing).astype(np.float32)

    def surface_water(self) -> Hydrology:
        """Current lake surface plus the exposed part of the fixed channel network."""
        water = self.world.hydrology
        return replace(water, lake_id=self.lake_id, lake_depth=self.lake_depth,
                       river=water.channel & (self.lake_id == 0), soil_moisture=self.freshwater)

    def _update_resources(self, duration: float) -> None:
        weather = self.weather
        update_resources(self.resources, self.world.soil, self.freshwater,
                         self.config.resources, weather.temperature, weather.sunlight,
                         weather.rainfall, weather.evaporation, duration, submerged=self.lake_id > 0,
                         spacing=self.spacing)

    def advance(self, real_seconds: float) -> int:
        if self.paused:
            return 0
        # Drop excess real-time backlog after a stall without changing simulation dt.
        self._credit = min(4.0, self._credit + max(0.0, real_seconds) * self.speed * 2)
        steps = int(self._credit)
        self._credit -= steps
        for _ in range(steps):
            self.step()
        return steps
