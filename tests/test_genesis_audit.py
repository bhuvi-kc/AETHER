from colorsys import rgb_to_hsv
from dataclasses import asdict
from math import pi

import pygame
import pytest

from aether.environment.config import WorldConfig
from aether.environment.space import Space
from aether.organisms.cell import ProtoCell
from aether.organisms.genome import Genome
from aether.persistence import load_simulation, save_simulation
from aether.visualization.cell_colours import COLOUR_MODES
from aether.visualization.dashboard import hue_bin_colours
from aether.visualization.genetic_views import gene_distribution
from aether.visualization.large_cells import TILE_SIDE
from aether.visualization.organisms import (MAX_SPRITE_SIDE, SPRITE_CACHE_BYTES, draw_organism, sprite_cache_info)
from aether.visualization.viewer import Viewer
from test_hydrology_viewer import display


@pytest.mark.parametrize("extent,zoom", [(4, 16), (0.01, 20), (5, 5), (512, 20)])
def test_extreme_organisms_use_bounded_surfaces_and_keep_projection(display, monkeypatch, extent, zoom):
    screen = pygame.display.set_mode((1366, 768))
    viewer = Viewer(screen, WorldConfig(width=128, height=96, space=Space(extent, extent)), max_zoom=zoom)
    viewer.zoom_at(viewer.map_area.center, 150)
    cell = ProtoCell(900, 0, extent / 2, extent / 2, diameter=1)
    viewer.cells = [cell]
    viewer.selected_cell = cell
    before = asdict(cell)
    real_surface, real_scale, real_buffer = pygame.Surface, pygame.transform.smoothscale, pygame.image.frombuffer
    allocations = []

    def bounded_surface(size, *args, **kwargs):
        assert max(size) <= MAX_SPRITE_SIDE, f"Unsafe sprite request {size}"
        allocations.append(size)
        return real_surface(size, *args, **kwargs)

    def bounded_scale(surface, size, *args, **kwargs):
        assert max(size) <= MAX_SPRITE_SIDE
        return real_scale(surface, size, *args, **kwargs)

    tiles = []

    def bounded_buffer(buffer, size, *args, **kwargs):
        assert max(size) <= TILE_SIDE
        tiles.append(size)
        return real_buffer(buffer, size, *args, **kwargs)

    monkeypatch.setattr(pygame, "Surface", bounded_surface)
    monkeypatch.setattr(pygame.transform, "smoothscale", bounded_scale)
    monkeypatch.setattr(pygame.image, "frombuffer", bounded_buffer)
    clip = viewer.map_area.inflate(-60, -60)
    screen.fill((4, 6, 9))
    screen.set_clip(clip)
    viewer.draw_cells(viewer.map_rect())
    projection = viewer.cell_projection()
    center = projection.center(cell)
    radius = projection.radius(cell)
    assert radius == max(round(3 * zoom), round(cell.radius * projection.scale))
    assert projection.pick(viewer.cells, center) is cell
    assert projection.pick(viewer.cells, (center[0] + radius + 3, center[1])) is None
    assert screen.get_at(center)[:3] != (4, 6, 9)
    assert screen.get_at((clip.left - 1, clip.centery))[:3] == (4, 6, 9)
    if extent == 4:
        assert radius >= 1300
    if extent != 512:
        assert tiles and not allocations
    assert asdict(cell) == before
    assert sprite_cache_info()[2] <= SPRITE_CACHE_BYTES


def test_adaptive_supersampling_keeps_full_detail_surface_bounded(display, monkeypatch):
    screen = pygame.display.set_mode((640, 480))
    calls = []
    original = pygame.Surface

    def bounded(size, *args, **kwargs):
        assert max(size) <= MAX_SPRITE_SIDE
        calls.append(size)
        return original(size, *args, **kwargs)

    monkeypatch.setattr(pygame, "Surface", bounded)
    draw_organism(screen, ProtoCell(1, 0, 0, 0), (320, 240), 250, detail=True, colour=(41, 99, 157))
    assert calls and max(calls[-1]) < 700  # The 3x and 2x surfaces would exceed the cap.


@pytest.mark.parametrize("size", [(640, 480), (1366, 768), (1920, 1080)])
def test_sidebar_fits_measured_fallback_fonts(display, monkeypatch, size):
    original = pygame.font.SysFont
    available = set(pygame.font.get_fonts())
    fallback = next((name for name in ("dejavusans", "liberationsans", "verdana", "arial") if name in available), None)
    # Simulate a fallback with a larger face and higher line metrics than UI sizing assumed.
    def substitute(_name, size, bold=False):
        return original(fallback, round(size * 1.23), bold=bold)

    monkeypatch.setattr(pygame.font, "SysFont", substitute)
    viewer = Viewer(pygame.display.set_mode(size), WorldConfig(width=60, height=46))
    viewer.selected = (30, 23)
    drawn = []

    def measure(value, x, y, *, font=None, **kwargs):
        if x >= viewer.panel_area.left:
            rect = pygame.Rect((x, y), (font or viewer.body_font).size(value))
            assert viewer.panel_area.contains(rect), (value, rect)
            drawn.append(value)
        original_text(value, x, y, font=font, **kwargs)

    original_text = viewer.text
    monkeypatch.setattr(viewer, "text", measure)
    viewer.draw()
    assert any(value.startswith("Land") and "Ocean" in value and "Lake" in value for value in drawn)


def test_hue_palette_wraps_without_changing_counts_or_circular_statistics():
    colours = hue_bin_colours(20)
    hues = [rgb_to_hsv(*(component / 255 for component in colour))[0] for colour in colours]
    assert hues == pytest.approx([(i + 0.5) / 20 for i in range(20)], abs=0.003)
    assert colours[0][0] == max(colours[0]) and colours[-1][0] == max(colours[-1])
    cells = [ProtoCell(i, 0, 0, 0, genome=Genome(pigment_hue=h)) for i, h in enumerate((0.99, 0.01, 0.01))]
    data = gene_distribution(cells, "pigment_hue")
    assert data.counts[0] == 2 and data.counts[-1] == 1 and sum(data.counts) == 3
    assert data.mean < 0.01 and data.deviation < 0.07 / (2 * pi)
    assert not any(gene_distribution([], "pigment_hue").counts)


def test_paused_cache_updates_after_in_place_changes_replacement_load_and_regeneration(display, tmp_path):
    viewer = Viewer(pygame.display.set_mode((800, 640)), WorldConfig(width=60, height=46))
    viewer.colour_mode = COLOUR_MODES.index("Energy")
    viewer.cells = [ProtoCell(1, 0, 150, 250, energy=20), ProtoCell(2, 0, 280, 240, energy=90)]

    def summarize():
        viewer.dashboard.update_data(viewer.cells, viewer.population_key)
        viewer.draw_cells(viewer.map_rect())
        return viewer.dashboard.stats

    first = summarize()
    assert summarize() is first and first["energy"] == 55
    saved_key = viewer.population_key
    assert viewer.environment.paused
    viewer.cells[0].energy = 12
    viewer.cells[1].health = 0
    viewer.notify_population_changed()
    changed = summarize()
    assert viewer.population_key != saved_key
    assert changed["living"] == changed["dead"] == 1 and changed["energy"] == 12
    assert viewer._colour_scale.low == viewer._colour_scale.high == 12

    save = tmp_path / "visualization.aether"
    save_simulation(save, viewer.environment, viewer.cells)
    loaded = load_simulation(save)
    viewer.cells = [ProtoCell(7, 1, 175, 225, energy=61), ProtoCell(8, 1, 70, 90, energy=9)]
    assert summarize()["energy"] == 35
    viewer.selected_cell = viewer.cells[0]
    viewer.environment = loaded.environment
    viewer.world = loaded.environment.world
    viewer.cells = loaded.population
    assert viewer.selected_cell is None
    assert summarize()["energy"] == 12

    old_population = viewer.cells
    viewer.generate()
    assert viewer.cells is not old_population
    assert summarize()["total"] == len(viewer.cells) and viewer.dashboard.stats is not changed
