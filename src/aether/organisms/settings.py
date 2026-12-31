"""Provisional rates per simulated hour, unless otherwise specified."""
from dataclasses import dataclass, fields

from aether.environment.settings import in_range


def _rates(config) -> None:
    for key in fields(config):
        in_range(key.name, getattr(config, key.name), 0, 1000)


@dataclass(frozen=True, slots=True)
class GeneticsConfig:
    diversity: float = 1.0

    def __post_init__(self) -> None:
        in_range("diversity", self.diversity, 0, 2)


@dataclass(frozen=True, slots=True)
class BiologyConfig:
    enabled: bool = True
    initial_population: int = 500
    max_step_hours: float = 1.0

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool:
            raise ValueError("enabled must be boolean")
        if type(self.initial_population) is not int or not 0 <= self.initial_population <= 100_000:
            raise ValueError("initial_population must be an integer between 0 and 100000")
        in_range("max_step_hours", self.max_step_hours, 0.1, 1)


@dataclass(frozen=True, slots=True)
class PhysiologyConfig:
    energy_threshold: float = 0.12
    hydration_threshold: float = 0.18
    starvation_damage: float = 2.0
    dehydration_damage: float = 3.0
    toxicity_damage: float = 2.0
    thermal_damage: float = 1.25
    optimum_min: float = -5.0
    optimum_max: float = 35.0
    tolerance_min: float = 6.0
    tolerance_max: float = 24.0
    thermal_span: float = 20.0

    def __post_init__(self) -> None:
        for key in ("energy_threshold", "hydration_threshold"):
            in_range(key, getattr(self, key), 0.001, 1)
        for key in ("starvation_damage", "dehydration_damage", "toxicity_damage", "thermal_damage"):
            in_range(key, getattr(self, key), 0, 100)
        in_range("optimum_min", self.optimum_min, -100, 100)
        in_range("optimum_max", self.optimum_max, self.optimum_min, 100)
        in_range("tolerance_min", self.tolerance_min, 0, 100)
        in_range("tolerance_max", self.tolerance_max, self.tolerance_min, 100)
        in_range("thermal_span", self.thermal_span, 0.001, 200)


@dataclass(frozen=True, slots=True)
class MetabolismConfig:
    nutrient_uptake: float = 0.48
    soil_release: float = 0.75
    water_uptake: float = 2.4
    water_loss: float = 1.15
    conversion_rate: float = 0.38
    energy_yield: float = 5.0
    waste_yield: float = 1.25
    maintenance: float = 1.15
    repair_rate: float = 0.25
    repair_cost: float = 1.5
    repair_threshold: float = 0.4

    def __post_init__(self) -> None:
        _rates(self)
        in_range("repair_threshold", self.repair_threshold, 0, 1)
        if min(self.energy_yield, self.repair_cost) <= 0:
            raise ValueError("energy_yield and repair_cost must be positive")


@dataclass(frozen=True, slots=True)
class ExcretionConfig:
    passive_coefficient: float = 0.025
    activation_threshold: float = 0.65
    active_rate: float = 0.6
    energy_cost: float = 0.65
    activation_cost: float = 0.05

    def __post_init__(self) -> None:
        _rates(self)
        in_range("activation_threshold", self.activation_threshold, 0, 10)
        if self.energy_cost <= 0:
            raise ValueError("active energy_cost must be positive")


@dataclass(frozen=True, slots=True)
class MovementConfig:
    max_speed: float = 0.82
    turn_rate: float = 1.15
    cost_per_su: float = 0.72
    slope_resistance: float = 14.0
    rest_probability: float = 0.22
    event_hours: float = 5.0
    turn_fraction: float = 0.35

    def __post_init__(self) -> None:
        _rates(self)
        in_range("rest_probability", self.rest_probability, 0, 1)
        in_range("turn_fraction", self.turn_fraction, 0, 1)
        in_range("event_hours", self.event_hours, 0.1, 1000)
        if self.cost_per_su <= 0:
            raise ValueError("cost_per_su must be positive")
