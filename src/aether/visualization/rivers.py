"""Rasterize connected channel segments over the geography map."""

from math import log2

import numpy as np
import pygame
from pygame import gfxdraw

from aether.environment.hydrology import Hydrology

def river_segments(water: Hydrology, threshold: float) -> np.ndarray:
    """Pack width and source/receiver centres in grid coordinates."""
    width = water.river.shape[1]
    runoff = water.accumulation.ravel()
    channel = water.river.ravel()
    lake = water.lake_id.ravel()
    downstream = water.downstream.ravel()
    segments = []
    lake_cells = np.flatnonzero((lake > 0) & (downstream >= 0))
    outlets = lake_cells[channel[downstream[lake_cells]]]
    for index in np.concatenate((np.flatnonzero(channel), outlets)).tolist():
        receiver = int(downstream[index])
        is_lake_outlet = lake[index] > 0
        flow = runoff[receiver] if is_lake_outlet else runoff[index]
        diameter = min(4.1, 0.85 + 0.40 * log2(flow / threshold))
        y, x = divmod(index, width)
        start = (x + 0.5, y + 0.5)
        end = start
        if receiver >= 0:
            y, x = divmod(receiver, width)
            end = (x + 0.5, y + 0.5)
        segments.append((diameter, *start, *end))
    return np.asarray(segments, dtype=float).reshape(-1, 5)


def draw_rivers(surface: pygame.Surface, water: Hydrology, threshold: float,
                detail: int, river_color: tuple[int, int, int], *, segments: np.ndarray | None = None) -> None:
    """Rasterize at map texture resolution for overview scales."""
    source = river_segments(water, threshold) if segments is None else segments
    draw_projected_rivers(surface, source, (0, 0), (detail, detail), river_color)


def draw_projected_rivers(surface: pygame.Surface, segments: np.ndarray, origin: tuple[int, int],
                          spacing: tuple[float, float], river_color: tuple[int, int, int],
                          viewport: pygame.Rect | None = None) -> None:
    """Draw each visible D8 link directly at screen scale when zoomed in."""
    sx, sy = spacing
    ox, oy = origin
    if viewport is not None:
        x, y = segments[:, 1], segments[:, 2]
        # At most one cell to the next vertex, plus the widest bank and cap.
        left, right = (viewport.left - ox) / sx - 4, (viewport.right - ox) / sx + 4
        top, bottom = (viewport.top - oy) / sy - 4, (viewport.bottom - oy) / sy + 4
        segments = segments[(x >= left) & (x <= right) & (y >= top) & (y <= bottom)]
    scale = min(spacing)
    strokes = [(diameter * scale, (round(ox + x * sx), round(oy + y * sy)),
                (round(ox + tx * sx), round(oy + ty * sy))) for diameter, x, y, tx, ty in segments]

    for color, padding in (((33, 84, 78), scale * 0.6), (river_color, 0)):
        for diameter, start, end in strokes:
            stroke = max(1, round(diameter + padding))
            pygame.draw.line(surface, color, start, end, stroke)
            if stroke >= 3:
                radius = (stroke + 1) // 2
                pygame.draw.circle(surface, color, start, radius)
                pygame.draw.circle(surface, color, end, radius)
                if viewport is not None:
                    gfxdraw.aacircle(surface, *start, radius, color)
                    gfxdraw.aacircle(surface, *end, radius, color)
