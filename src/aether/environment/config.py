"""Configuration for procedural geography."""

from dataclasses import asdict, dataclass, field, fields
from math import isfinite
from pathlib import Path
import tomllib

from aether.organisms.settings import (BiologyConfig, ExcretionConfig, GeneticsConfig, MetabolismConfig,
                                       MovementConfig, PhysiologyConfig)

from .settings import BiomeConfig, ClimateConfig, ClockConfig, ResourceConfig, in_range
from .space import Space

MAX_GRID_AXIS = 2048
MAX_GRID_CELLS = 1024**2
MAX_OCTAVES = 16


@dataclass(frozen=True, slots=True)
class HydrologyConfig:
    river_threshold: int = 220
    lake_min_depth: float = 0.002
    moisture_distance: float = 14.0
    moisture_slope_scale: float = 0.025
    scale_river_threshold: bool = True
    lake_seepage: float = 0.35
    lake_depth_scale: float = 5000.0

    def __post_init__(self) -> None:
        if type(self.river_threshold) is not int or self.river_threshold < 1:
            raise ValueError("river_threshold must be a positive integer")
        for name in ("lake_min_depth", "moisture_distance", "moisture_slope_scale"):
            value = getattr(self, name)
            if type(value) not in (int, float) or not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if self.lake_min_depth > 1:
            raise ValueError("lake_min_depth must be at most 1")
        if type(self.scale_river_threshold) is not bool:
            raise ValueError("scale_river_threshold must be true or false")
        in_range("lake_seepage", self.lake_seepage, 0, 100)
        in_range("lake_depth_scale", self.lake_depth_scale, 1, 1_000_000)


SECTIONS = {"hydrology": HydrologyConfig, "climate": ClimateConfig, "resources": ResourceConfig,
            "biomes": BiomeConfig, "clock": ClockConfig, "space": Space,
            "genetics": GeneticsConfig, "biology": BiologyConfig, "physiology": PhysiologyConfig,
            "metabolism": MetabolismConfig, "excretion": ExcretionConfig, "movement": MovementConfig}


@dataclass(frozen=True, slots=True)
class WorldConfig:
    width: int = 512
    height: int = 512
    seed: int = 42
    sea_level: float = 0.40
    octaves: int = 6
    persistence: float = 0.5
    lacunarity: float = 2.0
    island: bool = True
    hydrology: HydrologyConfig = field(default_factory=HydrologyConfig, kw_only=True)
    climate: ClimateConfig = field(default_factory=ClimateConfig, kw_only=True)
    resources: ResourceConfig = field(default_factory=ResourceConfig, kw_only=True)
    biomes: BiomeConfig = field(default_factory=BiomeConfig, kw_only=True)
    clock: ClockConfig = field(default_factory=ClockConfig, kw_only=True)
    space: Space = field(default_factory=Space, kw_only=True)
    genetics: GeneticsConfig = field(default_factory=GeneticsConfig, kw_only=True)
    biology: BiologyConfig = field(default_factory=BiologyConfig, kw_only=True)
    physiology: PhysiologyConfig = field(default_factory=PhysiologyConfig, kw_only=True)
    metabolism: MetabolismConfig = field(default_factory=MetabolismConfig, kw_only=True)
    excretion: ExcretionConfig = field(default_factory=ExcretionConfig, kw_only=True)
    movement: MovementConfig = field(default_factory=MovementConfig, kw_only=True)

    def __post_init__(self) -> None:
        for name, minimum in (("width", 2), ("height", 2), ("seed", 0), ("octaves", 1)):
            value = getattr(self, name)
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")
        if max(self.width, self.height) > MAX_GRID_AXIS or self.width * self.height > MAX_GRID_CELLS:
            raise ValueError(f"grid dimensions may use at most {MAX_GRID_AXIS} cells per axis and "
                             f"{MAX_GRID_CELLS:,} cells total")
        if self.octaves > MAX_OCTAVES:
            raise ValueError(f"octaves must be between 1 and {MAX_OCTAVES}")
        if self.seed.bit_length() > 128:
            raise ValueError("seed must fit in 128 unsigned bits")

        for name in ("sea_level", "persistence", "lacunarity"):
            value = getattr(self, name)
            if type(value) not in (int, float) or not -1e100 <= value <= 1e100 or not isfinite(value):
                raise ValueError(f"{name} must be a finite number")

        if not 0.0 <= self.sea_level <= 1.0:
            raise ValueError("sea_level must be between 0 and 1")
        if not 0.0 <= self.persistence <= 1.0:
            raise ValueError("persistence must be between 0 and 1")
        if self.lacunarity <= 1.0:
            raise ValueError("lacunarity must be greater than 1")
        if type(self.island) is not bool:
            raise ValueError("island must be true or false")
        for name, section_type in SECTIONS.items():
            if not isinstance(getattr(self, name), section_type):
                raise ValueError(f"{name} must be a {section_type.__name__}")

    @classmethod
    def from_toml(cls, path: str | Path) -> "WorldConfig":
        try:
            with Path(path).open("rb") as file:
                return cls.from_mapping(tomllib.load(file))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error

    @classmethod
    def from_mapping(cls, values: dict) -> "WorldConfig":
        if not isinstance(values, dict):
            raise ValueError("Configuration must contain named tables")
        unknown = values.keys() - {"world", *SECTIONS}
        if unknown:
            raise ValueError("Unknown configuration table(s): " + ", ".join(f"[{key}]" for key in sorted(map(str, unknown))))
        if "world" not in values:
            raise ValueError("Configuration requires a [world] table")
        world_fields = {item.name for item in fields(cls)} - SECTIONS.keys()
        world = _options("world", values["world"], world_fields)
        sections = {}
        for name, section in SECTIONS.items():
            options = _options(name, values.get(name, {}), {item.name for item in fields(section)})
            try:
                sections[name] = section(**options)
            except (ValueError, TypeError, OverflowError) as error:
                raise ValueError(f"[{name}] {error}") from error
        try:
            return cls(**world, **sections)
        except ValueError as error:
            raise ValueError(f"[world] {error}") from error

    def to_mapping(self) -> dict:
        values = asdict(self)
        sections = {name: values.pop(name) for name in SECTIONS}
        return {"world": values, **sections}


def _options(name: str, options: dict, allowed: set[str]) -> dict:
    if not isinstance(options, dict):
        raise ValueError(f"[{name}] must be a table")
    unknown = options.keys() - allowed
    if unknown:
        raise ValueError(f"[{name}] unknown option(s): {', '.join(sorted(map(str, unknown)))}")
    return options
