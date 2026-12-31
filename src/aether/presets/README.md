# World Presets

This directory contains six bundled TOML configurations for generating different starting environments. A preset is a set of parameter overrides, not a separate world-generation algorithm: every preset is loaded into `WorldConfig` and passed through the same `generate_world` pipeline.

## Available presets

| File / name | Intended environment | Notable overrides |
| --- | --- | --- |
| `temperate.toml` / `temperate` | Temperate Earth-like baseline | Seed `42`; climate-derived runoff. Other values use `WorldConfig` defaults. |
| `tropical.toml` / `tropical` | Warm, wetter world | Seed `17`, sea level `0.56`, warmer equatorial/polar settings, higher baseline precipitation, wind direction `85°`, and daily/seasonal temperature variation. |
| `arid.toml` / `arid` | Hot, dry, non-island world | Seed `321`, sea level `0.16`, island shaping disabled, higher temperatures, lower baseline precipitation, and higher evaporation. |
| `frozen.toml` / `frozen` | Cold world | Seed `73`, colder equatorial and polar temperatures, stronger lapse rate, lower precipitation, and seasonal temperature amplitude `8`. |
| `mountainous.toml` / `mountainous` | More rugged terrain | Seed `91`, island shaping disabled, seven terrain octaves, higher persistence, stronger lapse rate and orographic effects, and adjusted alpine thresholds. |
| `water.toml` / `water` | Water-dominated world | Seed `8`, sea level `0.69`, higher persistence, stronger maritime influence, and baseline precipitation `3.5`. |

The descriptions are design intentions. Actual land/water shares, climate values, and biome distribution depend on the generated terrain and the full configuration.

## Loading a preset

From the repository root:

```powershell
python -m aether.visualization --preset tropical
python -m aether.visualization --preset arid --seed 2026
```

Or load it from Python:

```python
from aether.environment.presets import PRESETS, load_preset
from aether.environment.world import generate_world

print(PRESETS)
config = load_preset("mountainous")
world = generate_world(config)
```

`PRESETS` maps each accepted preset name to its display label. `load_preset(name)` reads the matching TOML file from the installed `aether/presets` package and returns a validated `WorldConfig`. An unknown name raises `ValueError`.

## File format and customization

Preset files use the same tables as the main configuration format:

- `[world]` — seed, sea level, terrain noise parameters, island shaping, and dimensions when overridden.
- `[climate]` — temperature, maritime influence, wind, precipitation, evaporation, and runoff mode.
- `[clock]` — day/night and seasonal amplitudes or clock settings.
- `[biomes]` — habitat classification thresholds.

Only changed values need to be present. Omitted values are supplied by the corresponding configuration dataclass defaults. Hydrology and resource settings can also be overridden with `[hydrology]` and `[resources]` tables, although the current bundled presets do not define those tables.

To make a custom variant, copy a preset and change its values. Then load the copy as a regular configuration file:

```powershell
python -m aether.visualization --config configs/my-world.toml
```

A custom file must include a `[world]` table. Keep values within the ranges validated by `WorldConfig`, `ClimateConfig`, `ClockConfig`, `BiomeConfig`, `ResourceConfig`, and `HydrologyConfig`.

## Reproducibility

World generation is seeded. Loading the same preset with the same seed and dimensions produces deterministic terrain and derived world fields. The preset tests check deterministic terrain elevation, biome classification, and hydrology accumulation, and also check that the bundled presets produce the intended broad differences (for example, more ocean in `water`, warmer climate in `tropical`, and ice/alpine cells in `frozen` and `mountainous`).

Changing only the seed keeps the preset's parameter profile while generating a different world. Changing other settings may alter both the geography and its derived climate, hydrology, soil, and biome fields.
