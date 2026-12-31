"""Clip oversized organism anatomy to bounded screen tiles."""

from collections.abc import Iterator
from math import ceil

import numpy as np
import pygame


TILE_SIDE = 128


def _tiles(screen: pygame.Surface, center: tuple[int, int], extent: int) -> Iterator[pygame.Rect]:
    clip = screen.get_clip()
    x, y = center
    left, right = max(clip.left, x - extent), min(clip.right, x + extent + 1)
    top, bottom = max(clip.top, y - extent), min(clip.bottom, y + extent + 1)
    for row in range(top, bottom, TILE_SIDE):
        for column in range(left, right, TILE_SIDE):
            yield pygame.Rect(column, row, min(TILE_SIDE, right - column), min(TILE_SIDE, bottom - row))


def _axes(tile: pygame.Rect, center: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    x, y = center
    return (np.arange(tile.left - x, tile.right - x, dtype=np.float64)[None, :],
            np.arange(tile.top - y, tile.bottom - y, dtype=np.float64)[:, None])


def _blit(screen: pygame.Surface, tile: pygame.Rect, pixels: np.ndarray) -> None:
    screen.blit(pygame.image.frombuffer(pixels, tile.size, "RGBA"), tile.topleft)


def draw_large_cell(screen: pygame.Surface, center: tuple[int, int], radius: int,
                    colour: tuple[int, int, int], core: tuple[int, int], core_radius: int) -> None:
    """Evaluate the body, membrane, halo and core only at visible pixels."""
    for tile in _tiles(screen, center, ceil(radius * 1.20)):
        x, y = _axes(tile, center)
        distance = np.hypot(x, y)
        edge = np.clip(radius + 0.5 - distance, 0, 1)
        halo = np.clip((1.20 - distance / radius) * 210, 0, 42)
        if not halo.any() and not edge.any():
            continue

        light = np.clip(1 - np.hypot(x / radius + 0.22, y / radius + 0.28), 0, 1)
        rim = np.clip(1 + (distance - radius) / max(1, radius * 0.045), 0, 1) * edge
        core_distance = np.hypot(x - (core[0] - center[0]), y - (core[1] - center[1]))
        nucleus = np.clip(core_radius + 0.5 - core_distance, 0, 1)
        shade = (0.62 + 0.36 * light) * (1 - 0.38 * nucleus)
        pixels = np.empty((tile.height, tile.width, 4), dtype=np.uint8)
        for channel, component in enumerate(colour):
            pixels[..., channel] = component * shade + (255 - component) * 0.36 * rim
        pixels[..., 3] = halo * (1 - edge) + (210 + 26 * rim) * edge
        _blit(screen, tile, pixels)


def draw_large_outline(screen: pygame.Surface, center: tuple[int, int], radius: int,
                       colour: tuple[int, int, int]) -> None:
    for tile in _tiles(screen, center, radius + 2):
        x, y = _axes(tile, center)
        coverage = np.clip(1 - abs(np.hypot(x, y) - radius), 0, 1)
        if coverage.any():
            pixels = np.empty((tile.height, tile.width, 4), dtype=np.uint8)
            pixels[..., :3] = colour
            pixels[..., 3] = coverage * 255
            _blit(screen, tile, pixels)
