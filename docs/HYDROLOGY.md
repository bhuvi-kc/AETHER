# Static hydrology in v0.1.3

This page records the original drainage model. Current world generation adds a water balance over the same terrain-derived network. See [Environmental engine refinement](ENVIRONMENT_REFINEMENT.md).

`generate_world()` constructs `Terrain` and `Hydrology` together. The terrain generator still produces its original elevation and slope independently. Hydrology derives a conditioned drainage surface from it. The viewer reads both results and has no role in routing runoff.

## From elevation to water

1. **Ocean connectivity.** Flood through the existing sea-level mask from qualifying map-edge cells using eight-neighbor connectivity. Inland cells below sea level remain candidates for freshwater lakes. Ocean bathymetry is preserved for terrain rendering, and the conditioned ocean surface is set to sea level.
2. **Priority-Flood.** Start at the open perimeter and the ocean surface. Visit the lowest known boundary first using a min-heap. Newly discovered lower cells rise to that spill elevation and enter a FIFO queue at the current priority. The original elevations stay intact.
3. **D8 drainage.** Each non-ocean cell prefers the largest downhill drop per distance. A cardinal step spans one cell and a diagonal step spans √2 cells. Cells with no downhill step route across equal elevations via a breadth-first search seeded at lower exits and terminal cells. A flat link always goes toward an earlier wavefront, so it cannot form a cycle. Ocean cells and perimeter cells with no lower in-grid neighbor are terminal outlets.
4. **Runoff and watersheds.** Every non-ocean cell contributes one runoff unit. The engine accumulates donor contributions in topological order, then walks that order backward to assign an outlet ID. The ID is the terminal cell's row-major index plus one. At a coast, nearby cells can drain to different ocean outlets and belong to different watersheds.
5. **Lakes and rivers.** Connected positive fill depth outside the ocean defines lake candidates. The minimum peak depth suppresses shallow basins while keeping the shorelines of retained lakes. A non-ocean, non-lake cell becomes a river when its accumulation meets the threshold. The map connects channel cell centers along the routing graph and increases line width with runoff.
6. **Soil moisture.** A Euclidean distance transform measures distance to the nearest river or lake cell. The freshwater contribution falls exponentially with distance, and steeper terrain retains less. Freshwater cells carry a value of 1. Ocean cells are excluded from the soil-moisture view.

## Scope and trade-offs

- Uniform runoff represents contributing area in cells. Channel widths are visual estimates. Lake depths use normalized elevation and do not describe real-world depths in meters.
- Lakes are assumed filled to their spill elevations. Water balance, storage, seasonal flow, and infiltration are outside this model.
- D8 sends all flow to one neighbor. Grid alignment can remain visible, particularly on flats. The flow overlay shows the synthetic path across a filled lake, which is useful for tracing its outlet.
- The map boundary is open. Cutting a different extent would change edge outlets and could split a lake or watershed. By default the channel threshold is multiplied by `width × height / 512²`, keeping the same target area fraction as the sample count changes. Coarse grids use a minimum of two runoff units to avoid labeling every cell as a channel. Terrain sampling can still shift rivers and divides. Disable scaling when dimensions represent a changed extent at fixed cell size.

## Verification

The automated suite checks synthetic depressions, diagonal steps, ocean connectivity, confluences, runoff conservation, flat drainage, watershed labels, moisture, deterministic generation, and rendering and mouse inspection at multiple resolutions. Run `python -m pytest` in the project virtual environment.
