"""Configuration for environmental fields and the simulation clock."""

from dataclasses import dataclass
from math import isfinite


def in_range(name: str, value: float, low: float, high: float) -> None:
    if type(value) not in (int, float) or not low <= value <= high or not isfinite(value):
        raise ValueError(f"{name} must be a finite number from {low} to {high}")


@dataclass(frozen=True, slots=True)
class ClimateConfig:
    equatorial_temperature: float = 29.0
    polar_temperature: float = -12.0
    lapse_rate: float = 24.0
    maritime_strength: float = 0.60
    maritime_distance: float = 0.12
    wind_direction: float = 75.0
    wind_strength: float = 6.0
    baseline_precipitation: float = 2.7
    orographic_strength: float = 1.3
    evaporation_rate: float = 3.4
    runoff_mode: str = "climate"

    def __post_init__(self) -> None:
        for name, low, high in (
            ("equatorial_temperature", -80, 75), ("polar_temperature", -100, 60),
            ("lapse_rate", 0, 80), ("maritime_strength", 0, 1),
            ("maritime_distance", 0.001, 2), ("wind_direction", 0, 360),
            ("wind_strength", 0, 100), ("baseline_precipitation", 0, 100),
            ("orographic_strength", 0, 10), ("evaporation_rate", 0, 100),
        ):
            in_range(name, getattr(self, name), low, high)
        if self.polar_temperature > self.equatorial_temperature:
            raise ValueError("polar_temperature must not exceed equatorial_temperature")
        if self.runoff_mode not in ("uniform", "climate"):
            raise ValueError("runoff_mode must be 'uniform' or 'climate'")


@dataclass(frozen=True, slots=True)
class ResourceConfig:
    carrying_capacity: float = 100.0
    initial_stock: float = 0.35
    regeneration_rate: float = 0.45
    diffusion_rate: float = 0.035
    moisture_response: float = 0.75

    def __post_init__(self) -> None:
        in_range("carrying_capacity", self.carrying_capacity, 0, 1_000_000)
        in_range("initial_stock", self.initial_stock, 0, 1)
        for name in ("regeneration_rate", "diffusion_rate", "moisture_response"):
            in_range(name, getattr(self, name), 0, 100)


@dataclass(frozen=True, slots=True)
class BiomeConfig:
    ice_temperature: float = -13.0
    tundra_temperature: float = 2.0
    boreal_temperature: float = 12.0
    tropical_temperature: float = 23.0
    alpine_temperature: float = 10.0
    alpine_height: float = 0.36
    wetland_moisture: float = 0.66
    wetland_slope: float = 0.011
    desert_aridity: float = 0.36
    semi_arid_limit: float = 0.68
    grassland_aridity: float = 1.0

    def __post_init__(self) -> None:
        for name in ("ice_temperature", "tundra_temperature", "boreal_temperature",
                     "tropical_temperature", "alpine_temperature"):
            in_range(name, getattr(self, name), -120, 100)
        for name in ("alpine_height", "wetland_moisture", "wetland_slope"):
            in_range(name, getattr(self, name), 0, 1)
        for name in ("desert_aridity", "semi_arid_limit", "grassland_aridity"):
            in_range(name, getattr(self, name), 0, 100)
        if not self.ice_temperature < self.tundra_temperature < self.boreal_temperature < self.tropical_temperature:
            raise ValueError("biome temperature thresholds must increase from ice to tropical")
        if not self.desert_aridity < self.semi_arid_limit < self.grassland_aridity:
            raise ValueError("biome aridity thresholds must increase from desert to grassland")


@dataclass(frozen=True, slots=True)
class ClockConfig:
    tick_hours: float = 1.0
    day_hours: float = 24.0
    year_days: int = 96
    initial_day: int = 12
    initial_hour: float = 12.0
    initial_speed: float = 1.0
    day_night: bool = True
    seasons: bool = True
    daily_temperature: float = 5.0
    seasonal_temperature: float = 13.0
    seasonal_sunlight: float = 0.4
    seasonal_rainfall: float = 0.32

    def __post_init__(self) -> None:
        in_range("day_hours", self.day_hours, 4, 96)
        in_range("tick_hours", self.tick_hours, 0.1, self.day_hours / 2)
        in_range("initial_hour", self.initial_hour, 0, self.day_hours)
        in_range("initial_speed", self.initial_speed, 0.25, 8)
        for name, minimum in (("initial_day", 0), ("year_days", 4)):
            value = getattr(self, name)
            if type(value) is not int or not minimum <= value <= 100_000:
                raise ValueError(f"{name} must be an integer from {minimum} to 100000")
        for name in ("day_night", "seasons"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be true or false")
        for name, maximum in (("daily_temperature", 30), ("seasonal_temperature", 60),
                              ("seasonal_sunlight", 1), ("seasonal_rainfall", 1)):
            in_range(name, getattr(self, name), 0, maximum)
