# Environmental model

For the current lake water balance, physical grid units, and configuration behavior, see [Environmental engine refinement](ENVIRONMENT_REFINEMENT.md). The benchmark results below describe the v0.2.0 implementation.

World generation follows a one-way dependency chain. Geography produces elevation and slope. Ocean connectivity then supplies the coastline for climate normals. Hydrology uses those normals for optional weighted runoff. Choosing a different runoff model leaves the drainage graph and lake basins intact.

## Climate normals

| Field | Units | Approximation |
| --- | --- | --- |
| Latitude | −1 to +1 | Rows span a south pole, equator, and north pole. |
| Temperature | °C | Latitude gradient, elevation lapse rate, and exponential maritime moderation. The lapse rate is in °C per normalized elevation above sea level. |
| Sunlight | 0–1 relative | Latitude and a cloudiness proxy based on local precipitation. |
| Wind | m/s east and south | Prevailing bearing measured clockwise from north toward the direction of travel. Exposure varies over ocean and raised terrain. |
| Rainfall | mm/day | Baseline precipitation varies with latitude and maritime influence. Uphill wind enhances rain, and downwind loss plus descending air suppress it. |
| Potential evaporation | mm/day | An index scaled to daily depth that rises with temperature and sunlight. |
| Humidity, climate moisture | 0–1 | Humidity combines the local rainfall–evaporation balance with maritime influence. Climate moisture summarizes that balance on land. |
| Maritime influence | 0–1 | Exponential decay with ocean distance measured as a fraction of the map dimensions. |

Uniform runoff counts one unit per non-ocean cell. With `runoff_mode = "climate"`, local runoff is `max(rainfall − 0.55 × potential evaporation, 0) / 2`. Runoff is then in equivalents of 2 mm/day of effective precipitation per cell. The same topological pass accumulates either field with no flow through ocean cells. This approximation supplies long-term runoff, without lake-volume or atmospheric transport simulation.

## Soil and resources

Soil fertility and retention are static 0–1 indices. Gentle terrain retains more water and soil. Fertility also uses the annual climate balance and freshwater proximity. Carrying capacity is in abstract nutrient units per ground cell and scales with fertility. Ocean, lake, and river cells carry no soil nutrients.

The fixed-step environment owns dynamic 0–1 moisture and productivity fields and a nutrient stock in abstract units. Moisture relaxes toward a target set by water supply, evaporation, freshwater and retention. Productivity combines fertility with temperature, light and local moisture. Regeneration approaches cell capacity, and conservative diffusion exchanges stock between adjacent ground cells. The `[resources]` rates are per simulated day. Genesis consumes stock after this phase. See [Resource accounting](RESOURCE_ACCOUNTING.md).

## Habitat classification

Ocean and freshwater masks take priority. Cold and alpine thresholds come next, followed by wetland criteria for wet, gentle ground. The remaining terrain uses a rainfall-to-evaporation ratio adjusted by fertility to distinguish desert, semi-arid, and grassland. Annual temperatures separate boreal, temperate, and tropical forest-like potential. These classes use climate normals and remain stable during each simulated year. They represent habitat potential rather than simulated vegetation.

## Simulation time

The clock advances by `tick_hours` of a `day_hours`-hour day at every step. At 1× speed, the real-time scheduler requests two steps per second. Pause and single-step work independently of speed. The scheduler caps catch-up work after a stall while each simulated tick retains the same duration.

Daily daylight is shared across map longitudes. Annual temperature, sunlight, and rainfall vary sinusoidally, with opposite seasonal phases in the two hemispheres. Ocean influence damps daily and seasonal temperature swings. Every tick updates potential evaporation and humidity, then updates resource moisture and regeneration. It reuses terrain, ocean connectivity, drainage, long-term runoff, and habitat classes. Rainfall and soil moisture are local estimates, without dynamic lake levels or travel times through the drainage network.

## Verification and benchmarks

The 76-test suite ran on Windows with Python 3.13.5. It covers seeded generation, drainage conservation, windward rain and rain shadows, bounded resource updates over a simulated year, both hemispheres, presets, and viewer hit tests at 1366 × 768 and 1920 × 1080. The Windows viewer also passed native maximize, window resizing, fullscreen restoration, play and single-step checks. Rendering at the two target sizes was verified offscreen.

Headless results are medians across seeds 17, 42, and 73, with 32 updates per seed. Generation includes initial weather and resource setup.

| Scenario | World generation | Mean tick cost per seed, median across seeds |
| --- | ---: | ---: |
| 512 × 512, default uniform runoff | 0.703 s | 22.29 ms |
| 384 × 256, temperate preset weighted runoff | 0.215 s | 2.57 ms |

Caching seasonal drivers and using single-precision dynamic fields reduced the default update benchmark from 55.36 to 22.29 ms per tick. At 1920 × 1080 and 5× zoom, limiting Pygame resampling to the visible map reduced the median live temperature-overlay refresh from 75.31 to 30.27 ms. That measurement includes rebuilding the overlay texture and drawing the UI. It excludes the simulation tick itself. These are measurements on the development machine, not target frame-rate guarantees.

For the hydrology calibration, seed 42 had approximate channel-length indices of 11.05, 10.57, and 10.34 on 128², 256², and 512² grids with area scaling. With fixed cell thresholds the indices were 1.43, 3.99, and 10.34. This index is the number of river cells divided by the geometric mean grid dimension. It measures approximate channel length, rather than total river area or exact path agreement. Terrain coastlines and channels can still vary with grid sampling.
