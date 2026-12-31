"""Catchment-fed lake storage over a fixed drainage network."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .config import HydrologyConfig
from .hydrology import Hydrology


STAGES = 33


@dataclass(slots=True)
class LakeState:
    volume: NDArray[np.float64]
    overflow: NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class LakeModel:
    shape: tuple[int, int]
    footprint: NDArray
    basin: NDArray
    bed: NDArray
    floor: NDArray
    span: NDArray
    stage_volume: NDArray
    stage_cells: NDArray
    drainage_cells: NDArray
    drainage_basin: NDArray
    receiver: NDArray
    order: NDArray
    cell_area: float
    config: HydrologyConfig

    @property
    def capacity(self) -> NDArray:
        return self.stage_volume[:, -1]

    def depths(self, state: LakeState) -> NDArray:
        """Depth at the packed footprint cells, in normalized elevation units."""
        high = np.clip(np.count_nonzero(self.stage_volume < state.volume[:, None], axis=1), 1, STAGES - 1)
        basins = np.arange(self.capacity.size)
        start = self.stage_volume[basins, high - 1]
        span = self.stage_volume[basins, high] - start
        part = np.divide(state.volume - start, span, out=np.zeros_like(start), where=span > 0)
        stage = self.floor + self.span * (high - 1 + part) / (STAGES - 1)
        return np.maximum(0, stage[self.basin] - self.bed)

    def maps(self, depths: NDArray) -> tuple[NDArray, NDArray]:
        lake_id = np.zeros(self.shape, dtype=np.int32)
        lake_depth = np.zeros(self.shape)
        lake_depth.flat[self.footprint] = depths
        wet = depths > 0
        lake_id.flat[self.footprint[wet]] = self.basin[wet] + 1
        return lake_id, lake_depth

    def _weather_balance(self, rainfall: NDArray, evaporation: NDArray) -> tuple[NDArray, NDArray]:
        count = self.capacity.size
        rain = rainfall.ravel()
        evap = evaporation.ravel()
        cells = self.drainage_cells
        effective_rain = np.maximum(rain[cells] - 0.55 * evap[cells], 0)
        inflow = np.bincount(self.drainage_basin, effective_rain, minlength=count)
        surface = rain[self.footprint] - evap[self.footprint]
        balance = np.bincount(self.basin, surface, minlength=count) / np.maximum(1, self.stage_cells[:, -1])
        return inflow, balance - self.config.lake_seepage

    def initialize(self, rainfall: NDArray, evaporation: NDArray) -> LakeState:
        """Estimate equilibrium levels from climate normals and pass steady overflow downstream."""
        inflow, balance = self._weather_balance(rainfall, evaporation)
        initial = np.zeros(self.capacity.size)
        for index in self.order:
            area = self.stage_cells[index, -1]
            if inflow[index] + balance[index] <= 0:
                continue
            target = area if balance[index] >= 0 else min(area, inflow[index] / -balance[index])
            initial[index] = np.interp(target, self.stage_cells[index], self.stage_volume[index])
            if self.receiver[index] >= 0 and target == area:
                inflow[self.receiver[index]] += max(0, inflow[index] + balance[index] * area)
        return LakeState(initial, np.zeros_like(initial))

    def step(self, state: LakeState, rainfall: NDArray, evaporation: NDArray, days: float, depths: NDArray) -> None:
        inflow, balance = self._weather_balance(rainfall, evaporation)
        surface = np.bincount(self.basin, weights=(depths > 0), minlength=state.volume.size)
        # The first wet cell is the wetting/drying scale of a sub-grid pool.
        surface = np.maximum(surface, 1)
        change = (inflow + balance * surface) * (self.cell_area * days / self.config.lake_depth_scale)
        state.volume[:] = np.maximum(0, state.volume + change)
        state.overflow.fill(0)
        cap = self.capacity
        if np.any(state.volume > cap):
            for index in self.order:
                excess = state.volume[index] - cap[index]
                if excess > 0:
                    state.volume[index] = cap[index]
                    state.overflow[index] = excess
                    if self.receiver[index] >= 0:
                        state.volume[self.receiver[index]] += excess


def build_lake_model(elevation: NDArray, water: Hydrology, config: HydrologyConfig, cell_area: float) -> LakeModel:
    labels = water.lake_id.ravel()
    footprint = np.flatnonzero(labels)
    basin = labels[footprint] - 1
    count = int(labels.max())
    bed = elevation.ravel()[footprint]
    floor = np.full(count, np.inf)
    spill = np.zeros(count)
    np.minimum.at(floor, basin, bed)
    np.maximum.at(spill, basin, water.conditioned_elevation.ravel()[footprint])
    span = spill - floor
    # Bed elevations become cumulative area and storage samples for each level.
    relative = bed - floor[basin]
    index = np.minimum(STAGES - 1, (relative / span[basin] * (STAGES - 1)).astype(np.intp) + 1)
    bucket = basin * STAGES + index
    stage_cells = np.bincount(bucket, minlength=count * STAGES).reshape(count, STAGES).cumsum(axis=1)
    total_bed = np.bincount(bucket, relative, minlength=count * STAGES).reshape(count, STAGES).cumsum(axis=1)
    stage = span[:, None] * np.linspace(0, 1, STAGES)
    volume = np.maximum.accumulate(np.maximum(0, stage_cells * stage - total_bed) * cell_area, axis=1)

    receiver = np.full(count, -1, dtype=np.intp)
    order = np.empty(0, dtype=np.intp)
    drainage = np.empty(0, dtype=np.intp)
    target_basin = drainage
    if count:
        downstream = water.downstream.ravel().tolist()
        first = (labels - 1).tolist()
        # The latest cell of each lake in D8 topological order is its outlet.
        # Any downstream lake then has a later outlet, even across level flats.
        last = {}
        for cell in water.flow_order[::-1].tolist():
            target = downstream[cell]
            label = first[cell]
            if label >= 0:
                if label not in last:
                    last[label] = cell
                    if target >= 0:
                        receiver[label] = first[target]
            elif target >= 0:
                first[cell] = first[target]
        order = np.array(list(reversed(last)), dtype=np.intp)
        first = np.array(first, dtype=np.intp)
        drainage = np.flatnonzero((first >= 0) & (labels == 0))
        target_basin = first[drainage]
    return LakeModel(elevation.shape, footprint, basin, bed, floor, span, volume, stage_cells,
                     drainage, target_basin, receiver, order, cell_area, config)
