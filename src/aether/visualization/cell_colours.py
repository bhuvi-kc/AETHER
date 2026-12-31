"""Independent map colouring with explicit normalized or relative scales."""

from dataclasses import dataclass

from aether.organisms.cell import ProtoCell

from .genetic_views import gene_label


COLOUR_MODES = ("Natural", "Health", "Energy", "Hydration", "Nutrients", "Generation", "Gene")
_STOPS = ((83, 112, 165), (100, 196, 179), (243, 211, 126))
RAMP = tuple(tuple(round(a + (b - a) * (i % 128) / 127) for a, b in zip(_STOPS[i // 128], _STOPS[i // 128 + 1]))
             for i in range(256))


@dataclass(frozen=True, slots=True)
class ColourScale:
    mode: str
    gene: str
    low: float
    high: float
    empty: bool = False

    def colour(self, cell: ProtoCell) -> tuple[int, int, int]:
        value = getattr(cell.genome, self.gene) if self.mode == "Gene" else getattr(cell, self.mode.lower())
        fraction = (value - self.low) / (self.high - self.low) if self.high > self.low else 0.5
        return RAMP[round(255 * min(1, max(0, fraction)))]

    @property
    def legend(self) -> str:
        if self.mode == "Gene":
            return f"{gene_label(self.gene)}  0–1"
        if self.empty:
            return "No living cells"
        if self.low == self.high:
            return f"{self.mode}  {self.low:g} (uniform)"
        return f"{self.mode}  {self.low:g}–{self.high:g} (living)"


def build_colour_scale(cells: list[ProtoCell], mode: str, gene: str) -> ColourScale | None:
    if mode == "Natural":
        return None
    if mode == "Gene":
        return ColourScale(mode, gene, 0, 1)
    field = mode.lower()
    values = [getattr(cell, field) for cell in cells if cell.is_alive]
    return ColourScale(mode, gene, min(values, default=0), max(values, default=0), not values)
