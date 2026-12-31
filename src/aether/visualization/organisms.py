"""Pigmentation and shared organism rendering at map and observation scales."""

from colorsys import hsv_to_rgb
from collections import OrderedDict
from functools import lru_cache
from math import cos, pi, sin

import pygame
from pygame import gfxdraw

from aether.organisms.cell import ProtoCell

from .large_cells import draw_large_cell, draw_large_outline
from .theme import TEXT


MAX_SPRITE_SIDE = 768
MAX_SPRITE_RADIUS = 256
SPRITE_CACHE_BYTES = 32 * 1024**2
_sprites = OrderedDict()
_sprite_bytes = _sprite_hits = _sprite_misses = 0


@lru_cache(maxsize=16384)
def _pigment(hue: float, saturation: float, brightness: float, health: float) -> tuple[int, int, int]:
    vitality = max(0.0, min(1.0, health / 100.0))
    return tuple(round(channel * 255) for channel in hsv_to_rgb(hue, saturation, brightness * (0.55 + 0.45 * vitality)))


def cell_colour(cell: ProtoCell) -> tuple[int, int, int]:
    genome = cell.genome
    return _pigment(genome.pigment_hue, genome.pigment_saturation, genome.pigment_brightness, cell.health)


def _tint(colour: tuple[int, int, int], white: float) -> tuple[int, int, int]:
    return tuple(round(channel + (255 - channel) * white) for channel in colour)


def _tiny_sprite(radius: int, colour: tuple[int, int, int]) -> pygame.Surface:
    center = radius + 1
    sprite = pygame.Surface((center * 2 + 1,) * 2, pygame.SRCALPHA)
    pygame.draw.circle(sprite, (11, 25, 30), (center, center), center)
    pygame.draw.circle(sprite, colour, (center, center), radius)
    pygame.draw.circle(sprite, (214, 236, 230), (center - 1, center - 1), 1)
    return sprite


def sprite_cache_info() -> tuple[int, int, int]:
    """Return calls served, misses and retained RGBA pixel bytes."""
    return _sprite_hits, _sprite_misses, _sprite_bytes


def sprite_for(radius: int, colour: tuple[int, int, int], high: bool = False) -> pygame.Surface | None:
    if radius > MAX_SPRITE_RADIUS:
        return None
    global _sprite_bytes, _sprite_hits, _sprite_misses
    key = radius, colour, high
    sprite = _sprites.get(key)
    if sprite is not None:
        _sprite_hits += 1
        _sprites.move_to_end(key)
        return sprite
    _sprite_misses += 1
    sprite = _tiny_sprite(radius, colour) if not high and radius < 5 else _anatomy(radius, colour, high=high)
    size = sprite.get_pitch() * sprite.get_height()
    while _sprites and (_sprite_bytes + size > SPRITE_CACHE_BYTES or len(_sprites) >= 16384):
        _, old = _sprites.popitem(last=False)
        _sprite_bytes -= old.get_pitch() * old.get_height()
    _sprites[key] = sprite
    _sprite_bytes += size
    return sprite


def sprite_blit(sprite: pygame.Surface, position: tuple[int, int]) -> tuple[pygame.Surface, tuple[int, int]]:
    offset = sprite.get_width() // 2
    return sprite, (position[0] - offset, position[1] - offset)


def _anatomy(radius: int, colour: tuple[int, int, int], *, high: bool) -> pygame.Surface:
    if radius > MAX_SPRITE_RADIUS:
        raise ValueError("Oversized bodies must use viewport tiles")
    scale = 3 if high else 2
    while 2 * (round(1.20 * radius * scale) + scale) + 1 > MAX_SPRITE_SIDE:
        scale -= 1
    r = radius * scale
    center = round(1.20 * r) + scale
    surface = pygame.Surface((2 * center + 1,) * 2, pygame.SRCALPHA)
    origin = (center, center)
    for factor, opacity in ((1.20, 6), (1.14, 12), (1.09, 22), (1.04, 42)):
        pygame.draw.circle(surface, (*colour, opacity), origin, round(factor * r))
    pygame.draw.circle(surface, (*(round(c * 0.52) for c in colour), 241), origin, r)
    steps = 22 if high else 7
    for step in range(steps):
        fraction = step / steps
        size = round(r * (0.94 - 0.61 * fraction))
        shade = tuple(round(c * (0.67 + 0.33 * fraction)) for c in colour)
        position = (center - round(r * 0.22 * fraction), center - round(r * 0.28 * fraction))
        pygame.draw.circle(surface, (*shade, 202 + round(28 * fraction)), position, size)
    ring = pygame.Rect(center - r, center - r, 2 * r, 2 * r)
    pygame.draw.circle(surface, (*_tint(colour, 0.35), 236), origin, r, max(scale, round(r * 0.041)))
    pygame.draw.arc(surface, (*_tint(colour, 0.78), 235), ring.inflate(-scale * 2, -scale * 2),
                    0.58, 2.38, max(scale, round(r * 0.032)))
    pygame.draw.arc(surface, (*_tint(colour, 0.35), 159), ring.inflate(-round(r * 0.18), -round(r * 0.18)),
                    3.08, 5.05, max(1, scale // 2))
    if not high:
        pygame.draw.circle(surface, (*(round(c * 0.50) for c in colour), 230),
                           (center + r // 8, center + r // 10), max(scale, r // 3))
    size = 2 * (center // scale) + 1
    return surface if scale == 1 else pygame.transform.smoothscale(surface, (size, size))


def _dot(screen: pygame.Surface, position: tuple[int, int], radius: int, colour: tuple[int, int, int]) -> None:
    gfxdraw.filled_circle(screen, *position, radius, colour)
    gfxdraw.aacircle(screen, *position, radius, colour)


def _core_geometry(cell: ProtoCell, position: tuple[int, int], radius: int) -> tuple[tuple[int, int], int, float]:
    x, y = position
    identity = (cell.cell_id * 0.61803398875 + cell.genome.pigment_hue) % 1
    angle = cell.orientation + 2 * pi * identity
    core = (x + round(radius * 0.16 * cos(angle)), y + round(radius * 0.16 * sin(angle)))
    core_radius = max(2, round(radius * (0.31 + 0.035 * cell.genome.pigment_saturation)))
    return core, core_radius, angle


def _internal_details(screen: pygame.Surface, cell: ProtoCell, position: tuple[int, int], radius: int,
                      colour: tuple[int, int, int], phase: float) -> None:
    x, y = position
    core, core_radius, angle = _core_geometry(cell, position, radius)
    _dot(screen, core, core_radius, _tint(colour, 0.22))
    _dot(screen, core, max(1, core_radius - max(1, radius // 32)), tuple(round(c * 0.44) for c in colour))
    _dot(screen, (core[0] - core_radius // 5, core[1] - core_radius // 6), max(1, core_radius // 3), _tint(colour, 0.10))
    bright = _tint(colour, 0.52)
    granules = min(18, max(0, round(cell.nutrients / 2)))
    detail_count = 12 + granules
    for index in range(detail_count):
        drift = phase * (0.045 + 0.008 * (index % 4))
        bearing = angle + index * 2.399963 + 0.10 * sin(drift + index)
        distance = radius * (0.45 + (index % 6) * 0.057 + 0.026 * sin(drift + index * 0.4))
        spot = (x + round(distance * cos(bearing)), y + round(distance * sin(bearing)))
        bump = max(1, round(radius * (0.021 + 0.009 * (index % 3))))
        if index < granules:
            _dot(screen, spot, bump + 1, tuple(round(c * 0.54) for c in colour))
            _dot(screen, spot, bump, bright)
        else:
            _dot(screen, spot, bump, _tint(colour, 0.20))
    if cell.waste > 0:
        for index in range(min(5, max(1, round(cell.waste / 4)))):
            bearing = angle + 0.24 * index
            spot = (x + round(radius * 0.77 * cos(bearing)), y + round(radius * 0.77 * sin(bearing)))
            _dot(screen, spot, max(1, radius // 33), (163, 125, 102))
    shine = max(0.12, min(0.78, cell.hydration / 120))
    _dot(screen, (x - radius // 3, y - radius // 2), max(1, radius // 27), _tint(colour, shine))


def draw_organism(screen: pygame.Surface, cell: ProtoCell, position: tuple[int, int], radius: int,
                  selected: bool = False, *, detail: bool = False, phase: float = 0.0,
                  colour: tuple[int, int, int] | None = None, sprite: pygame.Surface | None = None) -> None:
    """Render the live cell without updating simulation state or drawing random numbers."""
    colour = colour if colour is not None else cell_colour(cell)
    high = detail or radius >= 72
    if radius > MAX_SPRITE_RADIUS:
        core, core_radius, _ = _core_geometry(cell, position, radius)
        draw_large_cell(screen, position, radius, colour, core, core_radius)
    else:
        if sprite is None:
            sprite = sprite_for(radius, colour, high)
        screen.blit(*sprite_blit(sprite, position))
        _draw_details(screen, cell, position, radius, colour, phase, high)
    if selected:
        draw_selection(screen, position, radius)


def _draw_details(screen: pygame.Surface, cell: ProtoCell, position: tuple[int, int], radius: int,
                  colour: tuple[int, int, int], phase: float, high: bool) -> None:
    if high:
        _internal_details(screen, cell, position, radius, colour, phase)
    elif radius >= 12:
        drift = cell.orientation + 0.2 * sin(phase * 0.06 + cell.cell_id)
        bright = _tint(colour, 0.38)
        for index in range(4 if radius >= 24 else 1):
            bearing = drift + index * 2.399963
            spot = (position[0] + round(radius * 0.52 * cos(bearing)), position[1] + round(radius * 0.52 * sin(bearing)))
            pygame.draw.circle(screen, bright, spot, max(1, radius // 15))


def draw_selection(screen: pygame.Surface, position: tuple[int, int], radius: int) -> None:
    if radius > MAX_SPRITE_RADIUS:
        draw_large_outline(screen, position, radius + 4, TEXT)
    else:
        gfxdraw.aacircle(screen, *position, radius + 4, TEXT)
