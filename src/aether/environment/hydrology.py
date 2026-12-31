"""Static drainage and freshwater over the terrain grid."""

from collections import deque
from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from math import hypot

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from .config import HydrologyConfig
from .terrain import Terrain


D8 = ((-1, 0), (0, -1), (0, 1), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1))
CONNECTIVITY = np.ones((3, 3), dtype=bool)


@dataclass(frozen=True, slots=True)
class Hydrology:
    """Grid fields indexed [y, x]. Downstream is a flat index, or -1 at an outlet."""

    ocean: NDArray[np.bool_]
    conditioned_elevation: NDArray[np.float64]
    downstream: NDArray[np.intp]
    accumulation: NDArray
    lake_id: NDArray[np.int32]
    lake_depth: NDArray[np.float64]
    river: NDArray[np.bool_]
    watershed: NDArray[np.intp]
    soil_moisture: NDArray[np.float64]
    channel_threshold: float
    local_runoff: NDArray
    flow_order: NDArray[np.intp]
    channel: NDArray[np.bool_]


def _perimeter(shape: tuple[int, int]) -> NDArray[np.bool_]:
    edge = np.zeros(shape, dtype=bool)
    edge[[0, -1], :] = True
    edge[:, [0, -1]] = True
    return edge


def _priority_flood(surface: NDArray, outlets: NDArray) -> NDArray:
    """Raise depressions to the lowest spill elevation reachable from an outlet."""
    width = surface.shape[1] + 2
    levels = np.pad(surface, 1).ravel().tolist()
    visited = bytearray(np.pad(outlets, 1, constant_values=True).ravel().tobytes())
    rows, columns = outlets.nonzero()
    seeds = ((rows + 1) * width + columns + 1).tolist()
    heap = [(levels[index], index) for index in seeds]
    heapify(heap)
    offsets = tuple(dy * width + dx for dy, dx in D8)
    flooded = deque()

    while heap or flooded:
        if flooded:
            level, index = flooded.popleft()
        else:
            level, index = heappop(heap)
        for offset in offsets:
            neighbor = index + offset
            if visited[neighbor]:
                continue
            visited[neighbor] = 1
            neighbor_level = levels[neighbor]
            if neighbor_level <= level:
                levels[neighbor] = level
                # This cell is already at the current minimum priority.
                flooded.append((level, neighbor))
            else:
                heappush(heap, (neighbor_level, neighbor))

    return np.array(levels).reshape(surface.shape[0] + 2, width)[1:-1, 1:-1].copy()


def _neighbors(dy: int, dx: int) -> tuple[tuple[slice, slice], tuple[slice, slice]]:
    def overlap(delta: int) -> tuple[slice, slice]:
        return slice(max(-delta, 0), min(-delta, 0) or None), slice(max(delta, 0), min(delta, 0) or None)

    y, other_y = overlap(dy)
    x, other_x = overlap(dx)
    return (y, x), (other_y, other_x)


def _drainage(surface: NDArray, ocean: NDArray, edge: NDArray, spacing: tuple[float, float]) -> NDArray:
    """Use the steepest downhill D8 step, then route flats toward their nearest exit."""
    height, width = surface.shape
    indices = np.arange(surface.size).reshape(surface.shape)
    downstream = np.full(surface.shape, -1, dtype=np.intp)
    best = np.zeros_like(surface)
    for dy, dx in D8:
        source, target = _neighbors(dy, dx)
        slope = (surface[source] - surface[target]) / hypot(dy * spacing[0], dx * spacing[1])
        steeper = (slope > best[source]) & ~ocean[source]
        best[source][steeper] = slope[steeper]
        downstream[source][steeper] = indices[target][steeper]

    unresolved = (downstream < 0) & ~ocean & ~edge
    if not unresolved.any():
        return downstream

    # Seed a breadth-first wave only where a flat touches a known exit.
    exits = np.zeros(surface.shape, dtype=bool)
    for dy, dx in D8:
        source, target = _neighbors(dy, dx)
        exits[source] |= ~unresolved[source] & unresolved[target] & (surface[source] == surface[target])

    queue = deque(np.flatnonzero(exits).tolist())
    levels = surface.ravel().tolist()
    waiting = bytearray(unresolved.ravel().tobytes())
    receivers = downstream.ravel()
    while queue:
        index = queue.popleft()
        y, x = divmod(index, width)
        for dy, dx in D8:
            if not (0 <= y + dy < height and 0 <= x + dx < width):
                continue
            neighbor = index + dy * width + dx
            if waiting[neighbor] and levels[index] == levels[neighbor]:
                receivers[neighbor] = index
                waiting[neighbor] = 0
                queue.append(neighbor)

    if any(waiting):
        raise RuntimeError("Conditioned terrain contains a flat without an outlet")
    return downstream


def _accumulate(downstream: NDArray, local_runoff: NDArray) -> tuple[NDArray, NDArray, NDArray]:
    """Topological runoff sum followed by a reverse pass that inherits outlet IDs."""
    receivers = downstream.ravel().tolist()
    counts = np.bincount(downstream[downstream >= 0], minlength=downstream.size).tolist()
    order = [index for index, count in enumerate(counts) if count == 0]
    runoff = local_runoff.ravel().tolist()
    # Appending a receiver when its last donor is processed also extends this traversal.
    for index in order:
        receiver = receivers[index]
        if receiver >= 0:
            runoff[receiver] += runoff[index]
            counts[receiver] -= 1
            if counts[receiver] == 0:
                order.append(receiver)

    if len(order) != downstream.size:
        raise RuntimeError("Drainage network contains a cycle")

    watershed = [0] * downstream.size
    for index in reversed(order):
        receiver = receivers[index]
        watershed[index] = index + 1 if receiver < 0 else watershed[receiver]

    return (np.array(runoff, dtype=local_runoff.dtype).reshape(downstream.shape),
            np.array(watershed, dtype=np.intp).reshape(downstream.shape), np.array(order, dtype=np.intp))


def classify_ocean(terrain: Terrain) -> NDArray[np.bool_]:
    edge = _perimeter(terrain.elevation.shape)
    return ndimage.binary_propagation(edge & terrain.water, structure=CONNECTIVITY, mask=terrain.water)


def calculate_hydrology(terrain: Terrain, sea_level: float, config: HydrologyConfig, *,
                        cell_area: float = 1.0, ocean: NDArray | None = None,
                        runoff: NDArray | None = None, estimate_moisture: bool = True,
                        spacing: tuple[float, float] = (1.0, 1.0)) -> Hydrology:
    edge = _perimeter(terrain.elevation.shape)
    if ocean is None:
        ocean = classify_ocean(terrain)
    if runoff is None:
        local_runoff = (~ocean).astype(np.int64)
    else:
        if runoff.shape != ocean.shape or not np.isfinite(runoff).all() or (runoff < 0).any():
            raise ValueError("runoff must have the terrain shape and be finite and nonnegative")
        local_runoff = np.where(ocean, 0.0, runoff).astype(np.float64, copy=False)
    surface = np.where(ocean, sea_level, terrain.elevation)
    conditioned = _priority_flood(surface, edge | ocean)
    downstream = _drainage(conditioned, ocean, edge, spacing)
    accumulation, watershed, order = _accumulate(downstream, local_runoff)

    depth = conditioned - terrain.elevation
    basins, basin_count = ndimage.label(~ocean & (depth > 0), structure=CONNECTIVITY)
    basin_peaks = np.zeros(basin_count + 1)
    np.maximum.at(basin_peaks, basins.ravel(), depth.ravel())
    retained = basin_peaks >= config.lake_min_depth
    retained[0] = False
    lake_id = np.where(retained, np.cumsum(retained, dtype=np.int32), 0)[basins]
    wet = lake_id > 0
    lake_depth = np.where(wet, depth, 0.0)
    threshold = config.river_threshold / cell_area if config.scale_river_threshold else config.river_threshold
    if config.scale_river_threshold and cell_area > 1:
        # A sub-cell reference area would otherwise classify almost the entire coarse map as channels.
        threshold = max(2.0, threshold)
    channel = ~ocean & (accumulation >= threshold)
    river = channel & ~wet

    moisture = (freshwater_moisture(terrain, ocean, wet | river, config, spacing)
                if estimate_moisture else np.zeros_like(depth))
    return Hydrology(ocean, conditioned, downstream, accumulation, lake_id, lake_depth,
                     river, watershed, moisture, threshold, local_runoff, order, channel)


def freshwater_moisture(terrain: Terrain, ocean: NDArray, freshwater: NDArray,
                        config: HydrologyConfig, spacing: tuple[float, float] = (1.0, 1.0)) -> NDArray:
    retention = 1 / (1 + terrain.slope / config.moisture_slope_scale)
    proximity = 0.0
    if freshwater.any():
        distance = ndimage.distance_transform_edt(~freshwater, sampling=spacing)
        proximity = np.exp(-distance / config.moisture_distance)
    moisture = np.where(freshwater, 1.0, (0.12 + 0.88 * proximity) * retention)
    moisture[ocean] = 0.0

    return moisture
