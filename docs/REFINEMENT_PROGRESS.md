# AETHER-002 and AETHER-003 progress

The work started on `feature/environment-refinement` from `0d39a89`. The pre-existing untracked `tests/test_population.py` is included in local test runs and belongs to the existing organism work.

- The baseline at `0d39a89` passed 90 tests on Python 3.13.5. At 512², the three-seed benchmark recorded 2.793 seconds generation and 80.79 ms/tick. The default arid preset measured 24.221% freshwater. Temperate nutrient capacities from 128² through 1024² were 805,507, 3,375,888, 13,451,362, and 51,494,886 units.
- Lake storage implemented and verified with 93 passing tests. Climate-weighted drainage is now the default. Legacy low-level hydrology still exposes the fully filled basin footprint for layout studies.
- `a133304` Added catchment-fed storage and the climate runoff default.
- `ec58533` Applied physical cell area and spacing to capacity, diffusion, slopes, distances, routing, and rendering. The full suite passed 95 tests.
- `4a9804a` Added strict TOML validation and memory safeguards. The full suite passed 103 tests.
- `02126f9` Added and benchmarked the independent spatial hash. The full suite passed 108 tests.
- `6090468` Added and verified atomic snapshots. The full suite passed 118 tests, including deterministic continued stepping and interrupted replacement.
- Final environmental comparisons, 1024² timings, and a generation/tick profile are recorded in [Environmental engine refinement](ENVIRONMENT_REFINEMENT.md). The spatial benchmark is in [Spatial index](SPATIAL_INDEX.md).

Final verification passed all 118 tests on Python 3.13.5. The native Windows viewer rendered the default configuration and arid seed 321, and verified physical aspect, ProtoCell spawning, live water views, and fullscreen restoration. Use the [learning guide](REFINEMENT_LEARNING_GUIDE.md) for the code reading order and [Persistence](PERSISTENCE.md) for the snapshot API.
