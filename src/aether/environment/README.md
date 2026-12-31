# Environment

The `environment` package builds and advances AETHER's simulated world. It turns a `WorldConfig` into a collection of terrain, water, climate, soil, and biome fields, then updates time-dependent weather and resource stocks during simulation.

## How it fits together

A world is generated in a fixed sequence:

1. `config.py` and `settings.py` define and validate the parameters.
2. `terrain.py` creates seeded elevation and slope fields.
3. `hydrology.py` derives ocean connectivity, drainage, rivers, lakes, watersheds, runoff accumulation, and freshwater influence.
4. `climate.py` estimates climate fields from terrain and ocean placement.
5. `resources.py` derives soil properties and initializes dynamic resource stocks.
6. `biomes.py` classifies each grid cell from the resulting environmental fields.
7. `world.py` assembles these results into one `World` object.

After generation, `simulation.py` advances the environment using the clock and weather drivers in `seasons.py`.

## Files

| File | Responsibility |
| --- | --- |
| `config.py` | `WorldConfig` and `HydrologyConfig`; loads TOML or mappings and validates world-level settings. |
| `settings.py` | Validated settings for climate, resources, biome thresholds, and the simulation clock. |
| `terrain.py` | Seeded multi-octave value-noise terrain generation; produces elevation, slope, land, and water masks. |
| `hydrology.py` | Static water-system calculations: ocean classification, depression filling, drainage routing, runoff accumulation, lakes, rivers, watersheds, and soil moisture. |
| `climate.py` | Deterministic climate normals, including temperature, rainfall, sunlight, humidity, wind, and evaporation estimates. |
| `seasons.py` | Time-dependent weather approximations derived from climate normals and the configured clock. |
| `resources.py` | Soil properties plus bounded resource stocks, regeneration, and diffusion. |
| `biomes.py` | Classifies cells into potential habitat types using water, temperature, moisture, slope, and aridity. |
| `world.py` | Coordinates generation and stores the results in the `World` dataclass. |
| `simulation.py` | `Environment`: fixed-step clock, weather updates, and resource updates. |
| `presets.py` | Loads one of the bundled TOML world presets. |
| `space.py` | Defines continuous world dimensions and converts positions to grid indices. |

## Main interfaces

### Generate a world

```python
from aether.environment.config import WorldConfig
from aether.environment.world import generate_world

config = WorldConfig(seed=42, width=512, height=512)
world = generate_world(config)
```

`World` exposes these generated fields:

- `terrain` — elevation, slope, land mask, and water mask.
- `hydrology` — ocean/lake/river information, drainage links, accumulation, watersheds, and freshwater moisture.
- `climate` — static climate estimates.
- `soil` — static soil characteristics.
- `biomes` — a NumPy grid of biome IDs (`uint8`).

### Start the simulation

```python
from aether.environment.simulation import Environment

environment = Environment(world, config)
environment.step()  # advance by one configured simulation tick
```

`Environment` starts paused. `step()` advances one fixed tick; `advance(real_seconds)` advances according to elapsed real time only when `paused` is false. The current simulated `days`, `hour`, and `season` are available as properties.

### Load configuration

```python
config = WorldConfig.from_toml("configs/default.toml")
```

The TOML configuration requires a `[world]` table. Optional tables configure `[hydrology]`, `[climate]`, `[resources]`, `[biomes]`, and `[clock]`.

## Important design notes

- Grid arrays are indexed `[y, x]` (row, column). Keep this convention when adding calculations or connecting modules.
- Terrain and the derived geography are deterministic for a given configuration and seed.
- World generation calculates static environmental fields first. The simulation then updates weather and resource stocks over time; it does not regenerate terrain each tick.
- Climate, rainfall, soil moisture, runoff, and related quantities are model estimates, not measured real-world values. Check `docs/ENVIRONMENT.md` and `docs/HYDROLOGY.md` for units, assumptions, and limitations before changing model behaviour.

## Tests

From the repository root, run the full suite:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Environment-specific tests include terrain, climate, hydrology, resources, seasons, biomes, presets, and integrated world generation.
