"""Benchmark seeded point populations without changing organism code."""

from random import Random
from statistics import median
from time import perf_counter
import tracemalloc

from aether.environment.space import Space
from aether.environment.spatial_index import SpatialIndex


def measure(count: int) -> None:
    rng = Random(42)
    extent = Space()
    entries = [(i, rng.random() * extent.width, rng.random() * extent.height) for i in range(count)]
    centers = [(rng.random() * extent.width, rng.random() * extent.height) for _ in range(1000)]
    builds, queries = [], []
    for _ in range(3):
        index = SpatialIndex[int](extent, 8)
        start = perf_counter()
        index.rebuild(entries)
        builds.append((perf_counter() - start) * 1000)
        start = perf_counter()
        result_count = sum(len(index.query_radius(x, y, 8)) for x, y in centers)
        queries.append((perf_counter() - start) * 1e6 / len(centers))

    tracemalloc.start()
    observed = SpatialIndex[int](extent, 8)
    observed.rebuild(entries)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{count:>6,}  {median(builds):>7.2f} ms build  {median(queries):>6.2f} us/query  "
          f"{current/2**20:.2f} MiB retained  {peak/2**20:.2f} MiB peak  {result_count/len(centers):.1f} returned")


if __name__ == "__main__":
    for size in (500, 1000, 5000, 10000, 50000):
        measure(size)
