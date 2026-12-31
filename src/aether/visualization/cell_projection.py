"""One physical-to-screen projection for organism rendering and picking."""

from collections.abc import Iterable

import pygame

from aether.environment.space import Space
from aether.organisms.cell import ProtoCell


class CellProjection:
    def __init__(self, rect: pygame.Rect, space: Space, zoom: float) -> None:
        self.rect = rect
        self.sx = rect.width / space.width
        self.sy = rect.height / space.height
        self.scale = min(self.sx, self.sy)
        self.minimum = max(3, round(3 * zoom))

    def center(self, cell: ProtoCell) -> tuple[int, int]:
        return round(self.rect.x + cell.x * self.sx), round(self.rect.y + cell.y * self.sy)

    def radius(self, cell: ProtoCell) -> int:
        return max(self.minimum, round(cell.radius * self.scale))

    def pick(self, cells: Iterable[ProtoCell], point: tuple[int, int]) -> ProtoCell | None:
        x, y = point
        nearest = None
        best = (float("inf"), float("inf"))
        left, sx = self.rect.left, self.sx
        for cell in cells:
            if not cell.is_alive:
                continue
            radius = self.radius(cell) + 2
            if abs(left + cell.x * sx - x) > radius + 0.5:
                continue
            cx, cy = self.center(cell)
            dx, dy = x - cx, y - cy
            distance = dx * dx + dy * dy
            key = distance, cell.cell_id
            if distance <= radius * radius and key < best:
                best, nearest = key, cell
        return nearest
