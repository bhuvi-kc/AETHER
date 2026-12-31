# AETHER

AETHER is an Earth-inspired, configurable artificial-life sandbox. Genesis seeds terrestrial ProtoCells in a world with terrain, rivers, climate, soils, potential habitats and seasonal lake storage. Press **Space** to start. Cells compete for nutrients, convert them to energy, exchange water and waste, explore terrain, pay for movement and repair, and can die. Dead cells are retained. There is no reproduction or resource-seeking intelligence.

Start with the [Genesis biology learning guide](docs/GENESIS_BIOLOGY_LEARNING_GUIDE.md). The [measurements and manual checklist](docs/GENESIS_BIOLOGY_PROGRESS.md) cover survival, accounting, performance and limitations.

## Launch on Windows PowerShell

Install Python **3.13.5** with the Python launcher. From the repository root, run the following commands.

```powershell
py -3.13 --version
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m aether.visualization --config configs/default.toml
```

Use `--seed 12345` alongside `--config` to reopen a world with that seed and the same terrain settings. Running without `--config` uses the built-in defaults, including a 512 × 512 grid.

| Control | Action |
| --- | --- |
| `1`–`4` or map view buttons | Terrain, Elevation, Slope, and Water |
| `5`–`8` or map view buttons | Flow accumulation, Watersheds, Soil moisture, and Lake depth |
| `R` or **New seed** | Generate a new seed using the current settings |
| `Tab` or sidebar tabs | Switch between Geography, Climate, and Habitat layers |
| `G` or **Configure** | Select a world preset or edit the seed, grid dimensions, and sea level, then regenerate |
| `Space`, `.`, `-` / `=` | Pause or resume, advance a single tick, or halve or double simulation speed |
| Left-click the map | Inspect coordinates, surface type, original and conditioned elevation, slope, moisture, runoff, watershed, downstream cell, and lake depth where applicable |
| Left-click an organism | Open its live magnified preview and Overview, Physiology, Genome, and Local environment tabs |
| `F`, `T` | In the ordinary cell inspector, toggle camera follow or a short visual trail. Manual pan and Home turn off follow |
| `M` | Expand the selected cell into the microscope or return to the inspector |
| Habitat → Waste | View accumulated expelled waste per SU². Hide cells with C to see the field clearly |
| `D` | Toggle the Population dashboard and browse its Genetics tab |
| `C`, `V`, `A` | Toggle cell visibility, cycle organism colouring, or toggle cellular animation |
| Wheel or `Page Up` / `Page Down` in the inspector | Scroll the current detail tab |
| Mouse wheel | Zoom around the pointer |
| Right or middle mouse drag | Pan the map |
| `Home` | Reset the map view |
| `F11` | Toggle fullscreen and restore the previous window size on return |
| `Esc` | Dismiss the active overlay or selection, then quit |

Map zoom defaults to 16×. To set another limit between 5× and 20×, add `--max-zoom` to the launch command. For example, `--preset tropical --max-zoom 20` starts the tropical preset with a 20× limit.

The [Genesis visualization guide](docs/GENESIS_VISUALIZATION.md) covers the microscope, genetic distributions, colours, and manual checks.

## Terrain settings

Edit [`configs/default.toml`](configs/default.toml) and relaunch. `[world]` width and height are grid-cell counts. `[space]` width and height are physical simulation units (SU) and default to 512 × 512 SU at any grid resolution. The grid supports 2–2048 cells on either axis with a total of up to 1,048,576 cells. The seed is a nonnegative integer, and octaves set the maximum number of noise layers (1–16). Persistence (0 to 1) sets each layer's amplitude, and lacunarity (greater than 1) sets its frequency multiplier. Set `island = false` to disable edge falloff.

The generator uses fractal Brownian motion. It fills a coarse lattice with seeded random values, interpolates smoothly between them, and adds finer layers with progressively adjusted amplitudes. The grid resolution limits the finest layer. Island shaping lowers the outer portion of the map before normalization, favoring water near the edges. Each world's original elevation is scaled to the 0–1 range. Cells at or below sea level qualify as ocean only when they connect to the edge through other cells at or below sea level. Inland lakes follow terrain depressions and may sit above sea level.

Slope is the magnitude of the original elevation gradient in normalized elevation units per SU. The slope view maps zero to the darkest color and the current world's steepest cell to the lightest color.

## Hydrology settings

The optional `[hydrology]` table in [`configs/default.toml`](configs/default.toml) controls channel density, lake visibility, and soil moisture. Relaunch after editing it.

| Setting | Default | Effect |
| --- | --- | --- |
| `river_threshold` | `220` | Minimum accumulated runoff area in equivalents·SU² when scaling is enabled. |
| `scale_river_threshold` | `true` | Apply the threshold in physical area units. Set to `false` for raw cell equivalents. |
| `lake_min_depth` | `0.002` | Minimum potential basin depth in normalized elevation units. |
| `lake_seepage` | `0.35` | Additional loss from the wet surface in mm/day. |
| `lake_depth_scale` | `5000.0` | Millimeters of water represented by one normalized lake-depth unit. |
| `moisture_distance` | `14.0` | Distance in SU over which the freshwater contribution to soil moisture falls to about 37%. |
| `moisture_slope_scale` | `0.025` | Slope at which ground retains half of its estimated moisture. |

Flow uses a logarithmic scale so small tributaries remain visible beside large rivers. Watershed colors denote shared outlets. Lake depth is the current stored water depth in normalized elevation units. Soil moisture is a unitless 0–1 estimate. See [Environmental engine refinement](docs/ENVIRONMENT_REFINEMENT.md) for the water balance and physical units.

## World presets and simulation settings

Choose a preset in **Configure**, or launch one from PowerShell.

```powershell
.\.venv\Scripts\python.exe -m aether.visualization --preset tropical --seed 17
```

`--preset` selects `temperate`, `tropical`, `arid`, `frozen`, `mountainous`, or `water`. Each preset is an ordinary [TOML file](src/aether/presets). Copy a file and launch it with `--config` to customize it. Runoff uses precipitation and evaporation by default. Set `[climate] runoff_mode = "uniform"` to restore equal runoff per non-ocean cell. Both modes use the same drainage graph.

The `[world]`, `[space]`, `[hydrology]`, `[climate]`, `[resources]`, `[biomes]`, and `[clock]` tables define initial conditions. Unrecognized keys produce configuration errors. The in-app editor applies a preset or changes seed, grid size, and sea level by regenerating. During a simulation, play, pause, single-step, and speed are live controls. Speed changes the number of ticks per real second while each tick keeps the same simulated duration.

The [environment design](docs/ENVIRONMENT.md) describes the climate and soil approximations. Headless integration examples are in [Spatial index](docs/SPATIAL_INDEX.md) and [Simulation persistence](docs/PERSISTENCE.md). The [learning guide](docs/REFINEMENT_LEARNING_GUIDE.md) gives a reading order through the implementation.

## Genesis simulation

The viewer starts paused. Click a cell, open **Physiology**, zoom in and press **F** and **T**. Use **.** to advance one fixed tick. Heading is clockwise from east, speed is SU/h, conversion is nutrients/h and releases are waste/h. Scroll to see the remaining readouts. **D** shows population statistics including combined death causes.

The optional `[genetics]`, `[biology]`, `[physiology]`, `[metabolism]`, `[excretion]` and `[movement]` tables in [default.toml](configs/default.toml) apply on generation. Defaults include 500 founders, diversity 1, hourly updates and an upper bound of one hour per biological substep. Set `enabled = false` under `[biology]` to keep the seeded population static. Set `initial_population = 0` for no cells. Existing presets inherit defaults.

See [Physiology](docs/PHYSIOLOGY.md), [Metabolism](docs/METABOLISM.md), [Resource accounting](docs/RESOURCE_ACCOUNTING.md), [Movement](docs/MOVEMENT.md) and [Snapshot migration](docs/PERSISTENCE.md) for units, equations and provisional parameters. Save and load are Python APIs.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Run the [headless benchmark](scripts/benchmark_environment.py) to measure generation and time per simulation tick on your machine.

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_environment.py
.\.venv\Scripts\python.exe scripts/audit_biology.py --ticks 192 --seeds 17 42
.\.venv\Scripts\python.exe scripts/audit_biology.py --benchmark --ticks 20
```
