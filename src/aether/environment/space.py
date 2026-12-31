from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class Space:
    width: float = 512.0
    height: float = 512.0

    def __post_init__(self) -> None:
        if not all(
            type(v) in (int, float) and 0.001 <= v <= 1_000_000 and isfinite(v)
            for v in (self.width, self.height)
        ):
            raise ValueError(
                "Physical world dimensions must be finite and between 0.001 and 1000000 SU"
            )

    def contains(self, x: float, y: float) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def grid_spacing(self, shape: tuple[int, int]) -> tuple[float, float]:
        """Return (row spacing, column spacing) in simulation units."""
        rows, columns = shape
        if rows < 1 or columns < 1:
            raise ValueError("Grid dimensions must be positive")
        return self.height / rows, self.width / columns

    def cell_area(self, shape: tuple[int, int]) -> float:
        dy, dx = self.grid_spacing(shape)
        return dy * dx

    def grid_index(
        self,
        x: float,
        y: float,
        shape: tuple[int, int]
    ) -> tuple[int, int]:

        if not self.contains(x, y):
            raise ValueError("Position outside world boundaries")

        rows, columns = shape

        self.grid_spacing(shape)
        row = min(rows - 1, int(y / self.height * rows))
        column = min(columns - 1, int(x / self.width * columns))

        return row, column
