"""Prepare the ordered map-cell draw list once per camera and population state."""

from dataclasses import dataclass

import pygame

from aether.organisms.cell import ProtoCell

from .cell_projection import CellProjection
from .organisms import cell_colour, draw_organism, draw_selection, sprite_blit, sprite_for


MAX_PREPARED_PIXEL_BYTES = 16 * 1024**2


@dataclass(slots=True)
class CellDraw:
    cell: ProtoCell
    position: tuple[int, int]
    radius: int
    colour: tuple[int, int, int]
    sprite: pygame.Surface | None


class CellLayer:
    def __init__(self) -> None:
        self.key = None
        self.operations: list[list[tuple[pygame.Surface, tuple[int, int]]] | CellDraw] = []
        self.prepared_pixel_bytes = 0

    def prepare(self, key: tuple, cells: list[ProtoCell], projection: CellProjection,
                viewport: pygame.Rect, colour_for=cell_colour) -> None:
        if key == self.key:
            return
        self.key = key
        self.operations.clear()
        self.prepared_pixel_bytes = 0
        batch = []
        for cell in cells:
            if not cell.is_alive:
                continue
            position, radius = projection.center(cell), projection.radius(cell)
            if not self._visible(viewport, position, radius):
                continue
            colour = colour_for(cell)
            sprite = sprite_for(radius, colour, high=radius >= 72)
            if sprite is not None:
                size = sprite.get_pitch() * sprite.get_height()
                if self.prepared_pixel_bytes + size <= MAX_PREPARED_PIXEL_BYTES:
                    self.prepared_pixel_bytes += size
                else:
                    sprite = None
            if sprite is not None and radius < 12:
                batch.append(sprite_blit(sprite, position))
            else:
                if batch:
                    self.operations.append(batch)
                    batch = []
                self.operations.append(CellDraw(cell, position, radius, colour, sprite))
        if batch:
            self.operations.append(batch)

    @staticmethod
    def _visible(viewport: pygame.Rect, position: tuple[int, int], radius: int) -> bool:
        x, y = position
        margin = radius * 1.21 + 4
        return (viewport.left - margin <= x < viewport.right + margin and
                viewport.top - margin <= y < viewport.bottom + margin)

    def draw(self, screen: pygame.Surface, phase: float, selected: ProtoCell | None,
             projection: CellProjection, viewport: pygame.Rect) -> None:
        for operation in self.operations:
            if isinstance(operation, list):
                screen.blits(operation, doreturn=False)
            else:
                draw_organism(screen, operation.cell, operation.position, operation.radius, phase=phase,
                              colour=operation.colour, sprite=operation.sprite)
        if selected is not None and selected.is_alive:
            position, radius = projection.center(selected), projection.radius(selected)
            if self._visible(viewport, position, radius):
                draw_selection(screen, position, radius)
