from random import Random

import pytest

from aether.environment.space import Space
from aether.environment.spatial_index import SpatialIndex


def test_operations_bounds_and_no_duplicate_results():
    space = Space(10, 18)
    index = SpatialIndex[str](space, 1.7)
    index.insert("one", 0, 0)
    index.insert("two", 3, 4)
    index.insert("duplicate-position", 3, 4)
    assert index.query_radius(0, 0, 5) == {"one", "two", "duplicate-position"}
    assert index.query_radius(3, 4, 0) == {"two", "duplicate-position"}
    index.move("two", 9.99, 17.99)
    with pytest.raises(ValueError):
        index.move("two", 10, 17.99)
    assert index.query_radius(0, 0, 5) == {"one", "duplicate-position"}
    assert index.remove("two") == (9.99, 17.99)
    assert len(index) == 2
    with pytest.raises(KeyError):
        index.remove("missing")
    with pytest.raises(ValueError):
        index.insert("one", 4, 1)


@pytest.mark.parametrize("size", [0.007, 2.3, 200])
def test_matches_brute_force_after_rebuild_and_moves(size):
    rng = Random(617)
    space = Space(97, 53)
    points = {index: (rng.random() * space.width, rng.random() * space.height) for index in range(1200)}
    index = SpatialIndex[int](space, size)
    index.rebuild((i, x, y) for i, (x, y) in points.items())
    for ident in range(90):
        new = (rng.random() * space.width, rng.random() * space.height)
        index.move(ident, *new)
        points[ident] = new

    for _ in range(50):
        x, y, radius = rng.random() * space.width, rng.random() * space.height, rng.random() * 28
        expected = {i for i, (px, py) in points.items() if (px-x)**2 + (py-y)**2 <= radius**2}
        assert index.query_radius(x, y, radius) == expected


def test_failed_rebuild_leaves_existing_index_and_empty_rebuild_clears_it():
    index = SpatialIndex[int](Space(), 12)
    index.insert(1, 5, 8)
    with pytest.raises(ValueError):
        index.rebuild([(2, 4, 5), (2, 6, 8)])
    assert index.query_radius(0, 0, 1000) == {1}
    index.rebuild([])
    assert not index.query_radius(0, 0, 1000)
    with pytest.raises(ValueError):
        index.query_radius(0, 0, float("inf"))
    with pytest.raises(ValueError):
        index.query_radius(-1, 0, 10)
