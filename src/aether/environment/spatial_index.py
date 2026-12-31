"""Independent spatial hash for objects with continuous world coordinates."""

from collections.abc import Hashable, Iterable
from math import floor, isfinite
from typing import Generic, TypeVar

from .space import Space


Identifier = TypeVar("Identifier", bound=Hashable)


class SpatialIndex(Generic[Identifier]):
    """Point positions in a finite Space. Bucket membership is purely geometric."""

    def __init__(self, space: Space, bucket_size: float) -> None:
        if (not isfinite(bucket_size) or bucket_size <= 0
                or not isfinite(max(space.width, space.height) / bucket_size)):
            raise ValueError("bucket_size must be positive and produce finite bucket coordinates")
        self.space = space
        self.bucket_size = bucket_size
        self._positions: dict[Identifier, tuple[float, float]] = {}
        self._buckets: dict[tuple[int, int], set[Identifier]] = {}

    def __len__(self) -> int:
        return len(self._positions)

    def _position(self, x: float, y: float) -> tuple[float, float]:
        if not self.space.contains(x, y):
            raise ValueError("Position outside world boundaries")
        return float(x), float(y)

    def _bucket(self, x: float, y: float) -> tuple[int, int]:
        return floor(x / self.bucket_size), floor(y / self.bucket_size)

    def insert(self, identifier: Identifier, x: float, y: float) -> None:
        if identifier in self._positions:
            raise ValueError(f"Identifier is already indexed: {identifier!r}")
        position = self._position(x, y)
        self._buckets.setdefault(self._bucket(*position), set()).add(identifier)
        self._positions[identifier] = position

    def _unlink(self, identifier: Identifier, key: tuple[int, int]) -> None:
        members = self._buckets[key]
        members.remove(identifier)
        if not members:
            del self._buckets[key]

    def remove(self, identifier: Identifier) -> tuple[float, float]:
        position = self._positions.pop(identifier)
        self._unlink(identifier, self._bucket(*position))
        return position

    def move(self, identifier: Identifier, x: float, y: float) -> None:
        old_key = self._bucket(*self._positions[identifier])
        position = self._position(x, y)
        new_key = self._bucket(*position)
        if old_key != new_key:
            self._unlink(identifier, old_key)
            self._buckets.setdefault(new_key, set()).add(identifier)
        self._positions[identifier] = position

    def rebuild(self, entries: Iterable[tuple[Identifier, float, float]]) -> None:
        """Replace the index after all input entries have passed validation."""
        replacement = SpatialIndex[Identifier](self.space, self.bucket_size)
        for identifier, x, y in entries:
            replacement.insert(identifier, x, y)
        self._positions = replacement._positions
        self._buckets = replacement._buckets

    def query_radius(self, x: float, y: float, radius: float) -> set[Identifier]:
        """Return distinct identifiers at distance <= radius from an in-bounds point."""
        x, y = self._position(x, y)
        if not isfinite(radius) or radius < 0:
            raise ValueError("radius must be finite and nonnegative")
        left, top = self._bucket(max(0, x - radius), max(0, y - radius))
        right, bottom = self._bucket(min(self.space.width, x + radius), min(self.space.height, y + radius))
        bucket_count = (right - left + 1) * (bottom - top + 1)
        if bucket_count > len(self._buckets):
            candidates = (members for (bx, by), members in self._buckets.items()
                          if left <= bx <= right and top <= by <= bottom)
        else:
            candidates = (self._buckets.get((bx, by), ()) for bx in range(left, right + 1)
                          for by in range(top, bottom + 1))
        squared_radius = radius * radius
        result = set()
        for members in candidates:
            for identifier in members:
                px, py = self._positions[identifier]
                dx, dy = px - x, py - y
                if dx * dx + dy * dy <= squared_radius:
                    result.add(identifier)
        return result
