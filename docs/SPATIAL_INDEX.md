# Spatial index

`SpatialIndex` stores identifiers at continuous points in an existing `Space`. The world uses half-open bounds `[0, width) × [0, height)` in simulation units (SU). Each point belongs to exactly one square bucket, computed by flooring its coordinates divided by the configured bucket size.

```python
from aether.environment.space import Space
from aether.environment.spatial_index import SpatialIndex

index = SpatialIndex[int](Space(512, 256), bucket_size=8)
index.rebuild([(1, 20.0, 8.5), (2, 24.0, 8.5)])
assert index.query_radius(20, 8.5, 4) == {1, 2}
index.move(2, 25.0, 8.5)
assert index.query_radius(20, 8.5, 4) == {1}
index.remove(1)
```

`insert(id, x, y)` adds a new identifier, `move(id, x, y)` updates an existing one, and `remove(id)` returns the old point. Duplicate insertions and out-of-bounds coordinates raise `ValueError`. Unknown identifiers raise `KeyError` on move or removal. `rebuild(entries)` replaces the index after all entries validate. `query_radius(x, y, radius)` returns an unordered set of identifiers inside or on the radius. A radius of zero finds coincident points. Sort IDs before processing them if deterministic iteration order matters.

The index looks up buckets intersecting a query's bounding square, then filters candidates by exact squared distance. It scans occupied buckets when the bounding square would traverse more buckets than the index contains. Clustered points or a very large query still require inspecting many points. The index represents points. Callers can query a larger radius and apply a second geometric filter when they eventually work with organism radii. The index is standalone and has no population or display dependencies.

## Measurements

Run `.\.venv\Scripts\python.exe scripts/benchmark_spatial_index.py` from the repository root. The benchmark uses a 512 × 512 SU world, uniform seeded points, 8 SU buckets, and 1,000 queries per trial at radius 8 SU. Times are medians of three trials. `tracemalloc` measures Python allocations added during construction, excluding the pre-existing input tuple list and interpreter overhead.

| Points | Build | Mean query | Retained / peak |
| ---: | ---: | ---: | ---: |
| 500 | 0.93 ms | 7.74 µs | 0.18 / 0.18 MiB |
| 1,000 | 2.02 ms | 8.33 µs | 0.35 / 0.35 MiB |
| 5,000 | 12.03 ms | 17.92 µs | 1.31 / 1.31 MiB |
| 10,000 | 19.12 ms | 23.17 µs | 2.13 / 2.13 MiB |
| 50,000 | 104.29 ms | 99.26 µs | 8.59 / 9.32 MiB |
