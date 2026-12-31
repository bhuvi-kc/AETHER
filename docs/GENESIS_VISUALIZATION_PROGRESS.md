# Genesis visualization progress

Branch `feature/genesis-visualization`, baseline `c65bf18`. Python 3.13.5 passed all 151 baseline tests, including the nine collaborator dashboard tests. All sampled founders occupied valid ground across six presets, two seeds, rectangular grids, and a 640 × 380 SU extent. The observed mismatch was in viewer hit-testing and terrain selection.

Baseline 1366 × 768 organism draw times at 1× / 5× were 1.96 / 1.28 ms for 500, 3.88 / 2.46 ms for 1,000, 19.98 / 12.47 ms for 5,000, and 42.27 / 26.39 ms for 10,000. Picking at 1× took about 471 µs for 500 and 10.73 ms for 10,000.

Shared projection and bounded cursor zoom are integrated. The persistent inspector preview, microscope, and map render live cells through the same renderer. Native captures show founders #408, #242, and #16 at 1366 × 768, 1920 × 1080, and 640 × 480 respectively. Dashboard tabs, circular hue statistics, relative colour scales and overlay isolation passed regression testing. The suite reached 161 passing tests.

The high-population benchmark exposed cache churn. The final pass batches tiny glyphs, uses bounded caches by detail level, and draws river strokes directly in the viewport at high zoom. All 161 tests passed after this pass. Native fullscreen and CLI checks passed, and the final screenshots were visually reviewed. The [visualization guide](GENESIS_VISUALIZATION.md) contains results, limitations, and manual verification instructions.

## Final audit against `70ff2b0`

- Reproduced the baseline with 161 passing Windows tests and recorded matching warmed median and p95 measurements.
- Added bounded organism sprites, a tiled viewport fallback, and a prepared organism draw list. Ten additional cases verify memory requests, physical hit geometry, wider fallback fonts, circular hue colours, and cache invalidation through a save/load round trip.
- Measured 171 passing tests on Windows and on headless Ubuntu under WSL, both with Python 3.13.5. The two original sidebar tests passed unchanged on Linux. Captured and reviewed the native individual inspector and hue histogram. The matching benchmark and allocation limits are in the [visualization guide](GENESIS_VISUALIZATION.md). The learning guide was expanded to cover the coordinate, raster, cache, statistics, and input implementations.
