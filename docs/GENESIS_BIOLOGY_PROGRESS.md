# Genesis biology progress

Work on `feature/life-cycle` started at clean commit `95e42fc`. Both the 21-gene phenotype implementation and Genesis visualization are present. Native baseline on the project virtual environment passed 188 tests in 9.87 s.

## Implementation log

1. Implemented uncached physiology and pure finite waste allocation. The environment holds area-integrated nutrient units, normalized moisture and Celsius weather.
2. Added validated settings, inherited rate factors, activity memory, separate stress and damage, paid repair and excretion. Passed 44 focused tests including persistence and phenotype regressions.
3. Implemented proportional sharing, water exchange, conversion, local returns and overflow, swept terrestrial movement and independent exploration. Clock tests, motion, metabolic and config checks passed (48). An initial 192-hour trial had zero contested default tiles. Limiting soil access to 0.75 units/SU²/h produced 121 and 103 contested updates for seeds 17 and 42. Versioning the new reservoirs and connecting the viewer are next.
4. Connected the fixed-step clock and added v3 archive validation with v1/v2 migration. Native suite passed 266 tests including exact save/resume, proportional competition, no postmortem updates, rectangular worlds, swept coastline motion and substeps. Next verify live displays and run the rendering benchmark.
5. Attached the viewer, added follow and bounded trail toggles, dashboard and inspector data, and a dynamic waste layer. Passed 38 focused viewer tests. Native Windows captures exposed a header collision. The corrected version separates the generation and follow controls. Captured 48 frames following #317 and verified fullscreen restoration, regeneration and live selection.
6. A 192-hour sweep across seven worlds and two seeds completed. Added the reusable audit, an extreme-tile precision guard and tests for unexplained and duplicate transfers. All 273 tests passed on Windows. Replaying the sweep and documenting equations, review choices and measured limits remain.
7. Final verification passed on Windows and Ubuntu under WSL, Python 3.13.5 and Pygame 2.6.1 on both. The second 14-case calibration after the precision guard reproduced every JSON result exactly. The four technical references and the [file-by-file learning guide](GENESIS_BIOLOGY_LEARNING_GUIDE.md) are complete.

## Verification record

Baseline was 188 tests. The final suite has 273 passing cases (9.89 s Windows, 12.67 s Ubuntu headless). All original tests and assertions remain. The WSL system Python lacked a Pygame wheel, so the Linux check used an isolated CPython 3.13.5 environment. The native Windows display check exercised fullscreen and restoration, Play, zoom, follow and trails, a live inspector, microscope, population dashboard, waste layer and regeneration. Offscreen tests also exercise 640 × 480, 1366 × 768 and 1920 × 1080.

Version 3 restored attached cells and environmental arrays exactly across 25 more scheduler calls after saving mid-run. Automated fixtures exercise both earlier formats, including fixed-reserve v2 founders. The older formats were reconstructed in tests. No historical user save was available for verification. See [migration](PERSISTENCE.md).

Native captures are in `$env:TEMP\aether-life-cycle` on the verification machine. `population.png` shows hour 26, `physiology.png` shows hour 56 and `microscope.png`, `dashboard.png` and `waste.png` show hour 74. `motion.apng` contains 48 distinct decodable frames of cell #317 at 8 frames per second, one simulated hour per frame. This is a six-second capture of the application's own display surface. The timing is controlled for recording. The files are outside Git.

## Controlled observations

The following commands run from the repository root.

```powershell
.\.venv\Scripts\python.exe scripts/audit_biology.py --ticks 192 --seeds 17 42
.\.venv\Scripts\python.exe scripts/audit_biology.py --benchmark --ticks 20
```

All runs started with 500 living cells and 0 retained dead. Grids were 512 × 512, physical extent 512 × 512 SU and steps one hour. Temperate inherits the same settings as default for the chosen seeds. Values below are measured, rounded for display. The script emits JSON with unrounded measurements. Percentages are the 10th, 50th and 90th percentiles among survivors at 192 h. N uses effective capacity. W uses total shared capacity.

| World | Seed | Living at 48 / 96 / 192 h | E % | H % | N % | W % |
| --- | ---: | --- | --- | --- | --- | --- |
| default | 17 | 500 / 500 / 491 | 38.4 / 78.9 / 98.5 | 99.3 / 99.5 / 99.7 | 93.5 / 95.3 / 98.5 | 26.6 / 31.2 / 36.3 |
| default | 42 | 500 / 500 / 487 | 37.3 / 80.0 / 98.4 | 99.3 / 99.5 / 99.8 | 93.8 / 96.1 / 98.6 | 26.2 / 31.3 / 37.6 |
| temperate | 17 | 500 / 500 / 491 | 38.4 / 78.9 / 98.5 | 99.3 / 99.5 / 99.7 | 93.5 / 95.3 / 98.5 | 26.6 / 31.2 / 36.3 |
| temperate | 42 | 500 / 500 / 487 | 37.3 / 80.0 / 98.4 | 99.3 / 99.5 / 99.8 | 93.8 / 96.1 / 98.6 | 26.2 / 31.3 / 37.6 |
| tropical | 17 | 500 / 500 / 492 | 32.3 / 72.6 / 98.3 | 99.3 / 99.5 / 99.6 | 93.6 / 95.7 / 98.6 | 26.6 / 31.4 / 36.3 |
| tropical | 42 | 500 / 500 / 495 | 34.4 / 72.7 / 98.4 | 99.3 / 99.4 / 99.6 | 93.5 / 95.8 / 98.5 | 26.2 / 31.2 / 37.0 |
| arid | 17 | 500 / 445 / 108 | 38.1 / 80.9 / 98.5 | 3.9 / 26.1 / 61.5 | 93.3 / 95.9 / 98.5 | 26.3 / 30.9 / 37.3 |
| arid | 42 | 500 / 410 / 121 | 37.5 / 84.5 / 98.4 | 1.3 / 27.5 / 61.4 | 93.1 / 95.3 / 98.6 | 26.6 / 30.6 / 36.4 |
| frozen | 17 | 500 / 360 / 44 | 33.9 / 39.4 / 80.6 | 99.8 / 99.9 / 99.9 | 92.8 / 94.7 / 97.7 | 26.8 / 30.1 / 34.9 |
| frozen | 42 | 500 / 366 / 49 | 38.9 / 42.8 / 79.7 | 99.8 / 99.9 / 99.9 | 92.2 / 95.3 / 98.3 | 27.5 / 32.5 / 37.8 |
| mountainous | 17 | 500 / 473 / 382 | 34.7 / 68.9 / 98.4 | 99.3 / 99.6 / 99.8 | 93.4 / 95.2 / 98.5 | 26.7 / 31.4 / 36.3 |
| mountainous | 42 | 500 / 489 / 412 | 34.3 / 70.3 / 98.3 | 99.2 / 99.6 / 99.8 | 93.6 / 95.8 / 98.6 | 26.5 / 31.2 / 37.4 |
| water | 17 | 500 / 500 / 497 | 37.2 / 84.1 / 98.5 | 99.3 / 99.5 / 99.6 | 93.7 / 96.0 / 98.8 | 26.5 / 31.2 / 36.6 |
| water | 42 | 500 / 500 / 500 | 39.0 / 85.0 / 98.5 | 99.3 / 99.5 / 99.7 | 93.6 / 96.0 / 98.7 | 26.4 / 31.4 / 37.1 |

### Measured fluxes

Soil figures are available N in millions at hours 0 and 192. Contention counts tile-substeps with at least two positive requests and insufficient accessible supply. Displaced N was returned to soil in these trials. Overflow was zero and is exercised separately by full-soil tests. External waste equals cumulative passive plus active W apart from rounding.

| World | Seed | Soil N millions | Contention | N withdrawn | N converted | N displaced | W passive | W active | Total SU | Travel E |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| default | 17 | 3.94 → 6.49 | 121 | 40498.6 | 36068.6 | 2873.2 | 13243.0 | 28651.8 | 42841.0 | 33793.9 |
| default | 42 | 4.71 → 7.72 | 103 | 40541.3 | 35921.1 | 3084.6 | 13545.2 | 28168.8 | 43000.9 | 33364.2 |
| temperate | 17 | 3.94 → 6.49 | 121 | 40498.6 | 36068.6 | 2873.2 | 13243.0 | 28651.8 | 42841.0 | 33793.9 |
| temperate | 42 | 4.71 → 7.72 | 103 | 40541.3 | 35921.1 | 3084.6 | 13545.2 | 28168.8 | 43000.9 | 33364.2 |
| tropical | 17 | 2.57 → 4.42 | 176 | 40775.1 | 36381.4 | 2836.6 | 12833.9 | 29442.6 | 41400.7 | 33082.9 |
| tropical | 42 | 2.89 → 4.95 | 154 | 40796.2 | 36196.9 | 3071.0 | 13102.4 | 28957.8 | 41266.7 | 32547.8 |
| arid | 17 | 2.91 → 3.21 | 40 | 29976.7 | 26585.7 | 1888.0 | 9839.3 | 20191.2 | 31332.1 | 25351.8 |
| arid | 42 | 2.86 → 3.14 | 48 | 29043.4 | 25614.4 | 1943.8 | 9567.8 | 19274.4 | 29743.6 | 23834.9 |
| frozen | 17 | 4.29 → 4.26 | 70 | 25549.8 | 22601.1 | 1460.0 | 7892.4 | 17163.0 | 25708.2 | 20213.1 |
| frozen | 42 | 5.05 → 5.03 | 72 | 25704.5 | 22609.4 | 1617.8 | 8124.5 | 16951.2 | 25878.5 | 20105.9 |
| mountainous | 17 | 3.85 → 5.21 | 90 | 37266.2 | 33195.8 | 2517.4 | 11569.8 | 26736.0 | 34698.3 | 29617.6 |
| mountainous | 42 | 4.02 → 5.45 | 119 | 38461.3 | 34122.2 | 2850.8 | 12088.7 | 27374.4 | 35440.0 | 30052.7 |
| water | 17 | 1.44 → 2.70 | 331 | 40384.0 | 35999.4 | 2822.8 | 12532.3 | 29262.6 | 41399.6 | 33174.6 |
| water | 42 | 1.68 → 3.03 | 317 | 40524.1 | 35916.9 | 3059.1 | 12854.2 | 28852.2 | 41202.7 | 32566.5 |

### Mortality and movement

Each combination in this table is counted once. The live dashboard counts a combined death under each contributing cause. Stationary blocked samples count living cells with zero observed speed and the blocked flag at tick end. They can include temporary shoreline contact. Each founder achieved positive travel at least once in every experiment.

| World | Seed | Peak SU/h | Stationary blocked samples | Deaths by combination |
| --- | ---: | ---: | ---: | --- |
| default | 17 | 0.974 | 392 | 2 starvation, 6 thermal, 1 starvation+thermal |
| default | 42 | 0.951 | 378 | 11 thermal, 2 starvation+thermal |
| temperate | 17 | 0.974 | 392 | 2 starvation, 6 thermal, 1 starvation+thermal |
| temperate | 42 | 0.951 | 378 | 11 thermal, 2 starvation+thermal |
| tropical | 17 | 0.964 | 654 | 4 starvation+thermal, 3 thermal, 1 starvation |
| tropical | 42 | 0.932 | 673 | 4 thermal, 1 starvation+thermal |
| arid | 17 | 0.949 | 199 | 271 dehydration, 114 dehydration+thermal, 5 starvation+dehydration, 1 starvation, 1 starvation+dehydration+thermal |
| arid | 42 | 0.941 | 229 | 236 dehydration, 141 dehydration+thermal, 1 starvation+dehydration, 1 starvation+dehydration+thermal |
| frozen | 17 | 0.972 | 290 | 454 thermal, 2 starvation+thermal |
| frozen | 42 | 0.931 | 293 | 450 thermal, 1 starvation+thermal |
| mountainous | 17 | 0.963 | 808 | 112 thermal, 5 starvation+thermal, 1 starvation |
| mountainous | 42 | 0.962 | 1113 | 84 thermal, 1 starvation+thermal, 2 starvation+dehydration, 1 dehydration |
| water | 17 | 0.959 | 692 | 3 starvation |
| water | 42 | 0.947 | 699 | None |

No moving endpoint fell outside active ground. Independent synthetic tests check the whole sweep across single-tile barriers, flooded tiles, corners and borders, including several grid resolutions, energy shortage and zero elapsed time. Blocked positions and the finite observation window prevent a guarantee of lifelong mobility. Shape changes in the sampled terrain can affect outcomes.

### Balance checks

Largest absolute residual for a single biological tick across all 2,688 tested ticks, computed after the environmental phase using [the separate stock equations](RESOURCE_ACCOUNTING.md).

| Balance | Maximum residual |
| --- | ---: |
| soil | 1.931e-9 |
| stored | 1.149e-12 |
| overflow | 0.000e+0 |
| displacement | 0.000e+0 |
| internal_waste | 1.421e-12 |
| expelled | 1.313e-11 |
| energy | 7.276e-12 |
| water | 7.184e-12 |

For default seed 42, 35,921.11 N were converted into 179,795.98 E and 44,901.39 W. Expenditure was 111,433.35 E basal, 20,007.47 E active release, 3,373.14 E repair and 33,364.22 E movement. 51,026.60 H entered and 41,133.71 H left. Soil regeneration occurs independently. Displacement, excretion and consumption have separate destinations and no waste becomes immediately available N.

## Interpretation and choices for review

- **Accessible stock.** In the first pass the default environment offered so much stock that even co-located requests never exceeded availability. The adopted per-area release ceiling of 0.75 N/SU²/h made sharing measurable. It is a provisional contact-area assumption sensitive to raster resolution, especially on very fine grids. A finite footprint across multiple tiles is a possible later experiment.
- **Storage burden.** A 1.25 W/N yield made displacement measurable with f = 1. At yield 1 or below the reaction cannot independently force displacement. The 25% extra burden represents abstract bulky residues. It needs review before introducing material recycling.
- **Energy and stress.** G0's maximum fuel rate is 1.9 E/h against 1.15 basal, with other costs conditional. The three seed-17 default deaths involving starvation had 13.75, 14.64 and 12.63 N remaining. Their respective maximum fuel rates were 1.376, 1.316 and 1.226 E/h against basal rates of 1.146, 1.221 and 1.090. The small remaining margins leave little for travel and active release. The controller has no energy-saving strategy. These are energy-deficit deaths with available substrate. The temperature mapping, damage rates, repair conditions and hydration supply need review. Default hydration stays high, while dehydration dominates arid deaths and thermal stress dominates frozen deaths.
- **Waste.** No toxicity deaths were recorded in this sweep. At hour 192 no retained default seed-17 cell was over its concentration tolerance. Isolated tests demonstrate toxicity damage and death. Long-term waste keeps accumulating externally because there is no recycling. The regulator and linear permeability assumptions need longer trials.
- **Travel.** A 0.82 SU/h reference speed, 1.15 rad/h maximum turn and 0.72 E/SU reference cost kept observed maximum speed below 1 SU/h in this sweep. Point collisions, static soil eligibility, temporary stranding, overlap, start-tile slope and free turning are deliberate simplifications. The model has no intelligence or adaptive targeting.

## Performance

Windows Python 3.13.5. Independent medians in ms over 20 updates after one warm-up, seed 42. Complete tick times include the two simulation phases. Each subsequent 1366 × 768 terrain draw includes a changed population and the Pygame dummy display flip. No tracing or scheduler wait is included. Independent medians need not add up.

| Cells | Environment | Biology | Complete tick | Draw |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 24.45 | 3.57 | 28.55 | 2.50 |
| 500 | 24.45 | 18.04 | 43.46 | 3.74 |
| 1,000 | 27.79 | 37.71 | 69.40 | 5.61 |
| 5,000 | 26.21 | 186.01 | 212.68 | 21.36 |

The native follow capture measured 8.51 ms median for the draw itself with a live inspector at 7.43×. The three transfer arrays occupy 6 MiB total at default resolution, 5 MiB above the previous single float32 stock. These bytes exclude the rest of the simulation and SDL. Large populations cannot maintain all fast playback settings. Profile the per-cell loops before optimizing further.

## Manual acceptance

1. Launch `.\.venv\Scripts\python.exe -m aether.visualization --config configs/default.toml --seed 42`. Confirm the clock starts paused. Select a cell. Wait, then single-step with the period key. Age should advance by one hour.
2. Open Physiology. Zoom in and toggle F and T. Press Space. Watch heading, speed and reserves change. Pan manually to cancel follow. Zoom and resize to verify picking and clamping.
3. Open M and scroll to the excretion and toxicity rows. Return with Esc. D opens population statistics, Genetics still works and Inspect restores the selection.
4. Choose Habitat → Waste and hide cells with C. Compare trails of accumulated waste against the numeric location reading. R should clear reservoirs, biological time, trails and selection.
5. Launch `--preset frozen --seed 42` instead of the default config. Increase speed with =. Compare the surviving and retained populations over eight days. Verify the headless snapshot example in [Persistence](PERSISTENCE.md).

## File inventory

Each path below is relative to the repository root. No baseline test file changed.

| Directory | Created | Modified |
| --- | --- | --- |
| root | — | README.md |
| configs | — | default.toml |
| docs | PHYSIOLOGY.md, METABOLISM.md, MOVEMENT.md, RESOURCE_ACCOUNTING.md, GENESIS_BIOLOGY_LEARNING_GUIDE.md, GENESIS_BIOLOGY_PROGRESS.md | DECISIONS.md, ENVIRONMENT.md, PERSISTENCE.md |
| scripts | audit_biology.py | — |
| src/aether/environment | — | config.py, simulation.py |
| src/aether/organisms | accounting.py, behaviour.py, biology.py, excretion.py, metabolism.py, movement.py, physiology.py, settings.py, survival.py | cell.py, phenotype.py, README.md |
| src/aether/persistence | — | load.py, save.py, schema.py |
| src/aether/visualization | — | cell_inspector.py, dashboard.py, palette.py, viewer.py, README.md |
| tests | test_physiology.py, test_waste.py, test_excretion.py, test_survival.py, test_metabolism.py, test_movement.py, test_biology_integration.py, test_biology_persistence.py, test_biology_viewer.py | — |

## Status and follow-up

All requested phases are implemented, including optional short trails. No organism reproduction, mutation, adaptive intelligence, aquatic feeding, decomposition or new genes were added. Results describe a finite controlled observation only. Next run a parameter-sensitivity and grid-resolution study before committing to new lifecycle rules. In particular compare survival and shared uptake on a common physical domain, and inspect whether low energy margins systematically prevent recovery.
