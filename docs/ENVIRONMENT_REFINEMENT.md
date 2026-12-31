# Environmental engine refinement

## Geometry and units

`WorldConfig.width` and `height` count environmental samples. `[space] width` and `height` describe physical extent in simulation units (SU); both default to 512 SU. The world uses continuous positions in `[0, width) × [0, height)`. For an `H × W` grid, row spacing is `space.height / H`, column spacing is `space.width / W`, and each cell represents the product of the two spacings in SU². The same geometry governs population spawn coordinates, map aspect, terrain slopes, drainage, freshwater distance, and nutrient capacity.

The terrain field remains normalized elevation. Slopes and soil slope thresholds now use normalized elevation change per SU. D8 compares downhill differences using the physical cardinal or diagonal run. The flat-routing tie breaker still uses discrete neighbor steps. Freshwater proximity uses an anisotropic Euclidean distance transform, with `[hydrology] moisture_distance` measured in SU. The channel threshold is now evaluated as `accumulation × cell area` in runoff equivalents·SU². Uniform runoff represents one equivalent per ground cell. Coarse grids retain a two-equivalent minimum within a cell-count calibration. Set `scale_river_threshold = false` to apply the threshold directly to the sum of cell equivalents.

`[resources] carrying_capacity` is fertile-ground nutrient density in units/SU². Cell capacity is `density × fertility × cell area`. Resource arrays and the inspector still store amounts per cell. The map displays density. Diffusion uses `[resources] diffusion_rate` in SU² per simulated day, with edge coefficients proportional to the inverse square of their spacing. Conservative paired fluxes and a saturating time factor keep stock bounded at large `dt`. The default fell from `0.14` to `0.035` because the old parameter was divided by four in the update for unit-spaced cells. Multiply old custom diffusion values by about one quarter to preserve their small-step effect at unit spacing.

## Drainage and lake storage

`calculate_hydrology` supplies the terrain-derived D8 graph, edge-connected oceans, drainage accumulation, and the **potential** lake footprint and spill levels. `generate_world` fits a `LakeModel` over that footprint and computes **actual** water from the climate. The conditioned surface remains a routing surface. Original elevation and the graph survive both changes of water availability and simulation ticks. To inspect potential coverage, use `world.lakes.footprint` and `world.lakes.capacity`. `world.hydrology.lake_id` and `lake_depth` describe actual water at generation. `environment.surface_water()` returns the current surface.

For each depression, 33 vertical samples tabulate wet cell count and storage using cumulative counts and sums of bed elevations. A reverse pass over the D8 graph assigns off-basin cells to the first lake they drain into. Each basin uses its last cell in topological order as an outlet. The chosen receiver, when present, has a later outlet, which makes the inter-lake graph acyclic. The initial stage balances climate-normal inflow against surface losses and sends steady excess downstream. At each tick:

1. Effective off-basin rain contributes `max(rain − 0.55 × potential evaporation, 0)` in mm/day to the first basin reached.
2. Direct rainfall, potential evaporation and seepage apply to the lake's wet footprint, using the basin-mean weather. A one-cell wetting scale lets a dry basin begin to fill.
3. The net rate is multiplied by cell area and timestep and divided by `lake_depth_scale`. Lake storage represents SU² × normalized depth. Volume is bounded below by zero and above by the spill capacity. Overflow enters the next lake or exits modeled storage.
4. The volume curve yields the new stage and depths. Freshwater cells saturate soil moisture. Nearby soil moisture picks up shoreline changes on the next six-tick proximity refresh.

`[climate] runoff_mode = "climate"` is the default for channel formation. `"uniform"` retains one equal contributing equivalent per non-ocean cell. Lake storage uses climate-aware rainfall and evaporation in either mode. `[hydrology] lake_seepage` defaults to 0.35 mm/day and `lake_depth_scale` to 5,000 mm per normalized depth unit. The scale controls how quickly seasonal rates change normalized levels. It does not set an arbitrary maximum freshwater fraction for a preset.

## Configuration and integration

The strict TOML parser accepts `[world]`, `[space]`, `[hydrology]`, `[climate]`, `[resources]`, `[biomes]`, and `[clock]`. It rejects unknown tables and keys and reports the table and source file when available. Grid dimensions range from 2 to 2,048 per axis, with at most 1,048,576 cells. Octaves are limited to 1–16. Physical dimensions range from 0.001 to 1,000,000 SU. `WorldConfig.to_mapping()` uses the same sections as the TOML parser; it supports the snapshot manifest without a second configuration schema.

Viewer integration is limited to live water modes and readouts, surface-aware river drawing, physical map and population coordinates, and unit labels. Save/load and spatial indexing expose headless APIs and have no viewer controls.

## Model limits

- Each lake uses a single stage, discretized storage curves and one chosen overflow outlet. Runoff and overflow have no travel lag. Precipitation on exposed basin beds is treated as infiltration, and open-water evaporation uses a climate proxy.
- Shoreline changes influence soil moisture and suppress productivity on newly flooded cells. Static fertility, soil capacity and spawn suitability use the initial shoreline. Biomes still represent static habitat potential.
- Terrain, coastlines and depressions change with sampling density. Fixed extents and cell-area integration keep resource totals comparable, while numerical differences in terrain and fertility still affect totals.
- Fine grids require more computation and memory. The grid limit is a guardrail. Large texture rendering and snapshot regeneration still run on the calling thread.

## Before and after measurements

Freshwater is the union of lake and river cells, expressed as a percentage of the entire grid. All comparisons use 512 × 512 grids. The baseline was `0d39a89`. Each cell in the table shows baseline → refined coverage. The last column includes the bundled seed where it differs from the three comparison seeds.

| Preset | Seed 17 | Seed 42 | Seed 73 | Additional bundled seed |
| --- | ---: | ---: | ---: | ---: |
| Temperate | 5.118 → 5.118% | 5.999 → 5.999% | 4.410 → 4.409% | — |
| Tropical | 5.005 → 5.005% | 6.873 → 6.873% | 6.068 → 6.068% | — |
| Arid | 26.746 → 0.000% | 18.003 → 0.000% | 22.117 → 0.000% | 321 · 24.221 → 0.000% |
| Frozen | 5.253 → 5.253% | 6.093 → 6.093% | 4.383 → 4.383% | — |
| Mountainous | 34.003 → 33.842% | 26.228 → 25.882% | 21.954 → 21.635% | 91 · 30.680 → 30.363% |
| Water-dominated | 3.354 → 3.354% | 4.396 → 4.396% | 5.048 → 5.048% | 8 · 1.783 → 1.783% |

Climate normals in the sampled arid preset generate no effective catchment runoff and evaporation plus seepage outweighs direct rain. Many non-arid basins receive enough inflow to fill to their spill levels, including large depressions in the mountainous preset. A synthetic bowl test confirms dry, partially filled and full stages.

The resolution sweep uses the temperate preset and seed 42, with a fixed 512 × 512 SU extent. Generation includes constructing the initial environment. Tick cost averages 12 updates at each resolution. The channel-length index is the number of river cells divided by the geometric mean grid dimension.

| Grid | Baseline nutrient capacity | Refined nutrient capacity | Initial stock | Channel index | Generation / tick |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 128² | 805,507 | 12,501,147 | 4,375,401 | 8.703 | 0.142 s / 3.33 ms |
| 256² | 3,375,888 | 13,112,086 | 4,589,230 | 8.227 | 0.619 s / 10.61 ms |
| 512² | 13,451,362 | 13,451,362 | 4,707,977 | 8.145 | 2.936 s / 75.23 ms |
| 1024² | 51,494,886 | 13,618,370 | 4,766,429 | 7.912 | 13.561 s / 301.83 ms |

The standard 512² three-seed benchmark measured a baseline median of 2.793 s generation and 80.79 ms/tick. The refined run measured 2.658 s and 78.30 ms. The default runoff input changed between the runs, and timings vary across runs. The profile still puts Priority-Flood and accumulation at the top of world-generation costs, with resource updates and weather evaluation dominating ticks. The lake balance reuses precomputed catchments and stage curves. These measurements describe the development machine with Python 3.13.5.

```powershell
.\.venv\Scripts\python.exe scripts/audit_environment_refinement.py
.\.venv\Scripts\python.exe scripts/benchmark_environment.py
```
