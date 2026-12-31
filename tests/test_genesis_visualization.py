from dataclasses import asdict, fields, replace
from random import getstate

import numpy as np
import pygame
import pytest

from aether.environment.config import WorldConfig
from aether.environment.space import Space
from aether.organisms.cell import ProtoCell
from aether.organisms.genome import Genome
from aether.visualization.cell_colours import build_colour_scale
from aether.visualization.dashboard import PopulationDashboard, display_value
from aether.visualization.genetic_views import GENES, gene_distribution
from aether.visualization.organisms import cell_colour, draw_organism
from aether.visualization.viewer import Viewer
from test_hydrology_viewer import display


def _click(viewer, position, button=1):
    return viewer.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=button))


def _key(viewer, value):
    return viewer.handle_event(pygame.event.Event(pygame.KEYDOWN, key=value, mod=0))


@pytest.fixture
def observations(display):
    screen = pygame.display.set_mode((1080, 700), pygame.RESIZABLE)
    viewer = Viewer(screen, WorldConfig(width=99, height=61, space=Space(512, 317)))
    first = ProtoCell(11, 2, 70, 105, diameter=25, nutrients=14, genome=Genome(pigment_hue=0.10))
    second = ProtoCell(16, 1, 140, 165, diameter=17, waste=6, genome=Genome(pigment_hue=0.64))
    viewer.cells = [first, second]
    return viewer, first, second


def test_preview_uses_live_object_and_tabs_keep_its_stage(observations, monkeypatch):
    viewer, first, second = observations
    observed = []
    from aether.visualization import cell_inspector
    original = cell_inspector.draw_organism

    def spy(surface, cell, center, radius, **kwargs):
        observed.append((cell, center, radius, kwargs))
        return original(surface, cell, center, radius, **kwargs)

    monkeypatch.setattr(cell_inspector, "draw_organism", spy)
    projection = viewer.cell_projection()
    x, y = projection.center(first)
    _click(viewer, (x + projection.radius(first) - 1, y))
    assert viewer.selected_cell is first
    row, column = viewer.space.grid_index(*first.position, viewer.world.terrain.elevation.shape)
    assert viewer.selected == (column, row)
    initial = viewer.inspector.layout(viewer)
    for i, tab in enumerate(initial.tabs):
        _click(viewer, tab.center)
        viewer.draw()
        assert viewer.inspector.tab == i and viewer.selected_cell is first
        assert viewer.inspector.layout(viewer).stage == initial.stage
        assert observed[-1][0] is first and observed[-1][-1]["detail"]
    assert viewer.inspector.rows(viewer, first)[0][1] == f"{column}, {row}"
    _click(viewer, projection.center(second))
    viewer.draw()
    assert viewer.selected_cell is second and observed[-1][0] is second


def test_observation_transitions_and_modal_input(observations):
    viewer, first, _ = observations
    point = viewer.cell_projection().center(first)
    _click(viewer, point)
    _key(viewer, pygame.K_m)
    assert viewer.microscope_open
    zoom, tick = viewer.zoom, viewer.environment.tick
    _key(viewer, pygame.K_PERIOD)
    _click(viewer, viewer.map_area.center)
    assert (viewer.zoom, viewer.environment.tick, viewer.selected_cell) == (zoom, tick, first)
    assert _key(viewer, pygame.K_ESCAPE) and not viewer.microscope_open
    assert viewer.selected_cell is first
    _key(viewer, pygame.K_d)
    assert viewer.dashboard_open
    _key(viewer, pygame.K_g)
    _key(viewer, pygame.K_SPACE)
    _click(viewer, viewer.map_area.center, 3)
    assert viewer.drag_button is None and viewer.world_editor is None and viewer.environment.paused
    _, _, controls = viewer.dashboard._layout(viewer.screen, viewer.ui_scale)
    _click(viewer, controls["inspect"].center)
    assert viewer.selected_cell is first and not viewer.dashboard_open
    _key(viewer, pygame.K_c)
    assert not viewer.show_cells and viewer.selected_cell is None
    _click(viewer, point)
    assert viewer.selected_cell is None and viewer.selected is not None
    _key(viewer, pygame.K_ESCAPE)
    assert viewer.selected is None
    assert not _key(viewer, pygame.K_ESCAPE)


def test_selection_removal_regeneration_and_tie_breaking(observations):
    viewer, first, second = observations
    second.x, second.y = first.position
    viewer.cells.reverse()
    point = viewer.cell_projection().center(first)
    _click(viewer, point)
    assert viewer.selected_cell is first
    viewer.cells.remove(first)
    viewer.draw()
    assert viewer.selected_cell is None
    _click(viewer, point)
    assert viewer.selected_cell is second
    viewer.generate()
    assert viewer.selected_cell is None and not viewer.microscope_open


@pytest.mark.parametrize("size", [(640, 480), (1366, 768), (1920, 1080)])
def test_observation_layout_fits(size, observations):
    viewer, first, _ = observations
    viewer.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
    viewer.update_layout()
    viewer.selected_cell = first
    viewer.inspector.tab = 2
    for microscope in (False, True):
        viewer.microscope_open = microscope
        layout = viewer.inspector.layout(viewer, microscope)
        assert viewer.screen.get_rect().contains(layout.panel)
        assert layout.panel.contains(layout.stage) and layout.stage.contains(layout.expand)
        assert layout.information.height > 0
        assert layout.panel.contains(layout.information)
        assert not layout.stage.colliderect(layout.information)
        assert all(layout.panel.contains(tab) and not tab.colliderect(layout.stage) for tab in layout.tabs)
        viewer.draw()


def test_detailed_rendering_is_deterministic_readonly_and_reflects_health(observations):
    viewer, first, _ = observations
    original = asdict(first)
    rng = np.random.default_rng(71)
    before_rng = rng.bit_generator.state
    python_rng = getstate()

    def render():
        image = pygame.Surface((270, 270))
        image.fill((11, 22, 29))
        draw_organism(image, first, (135, 135), 90, detail=True, phase=viewer.cell_phase)
        return pygame.image.tobytes(image, "RGB")

    before = render()
    viewer.advance(1.3)
    assert render() == before  # no elapsed animation during pause
    assert asdict(first) == original and rng.bit_generator.state == before_rng and getstate() == python_rng
    viewer.environment.paused = False
    viewer.advance(0.25)
    assert viewer.cell_phase > 0
    first.health = 13
    assert render() != before
    assert cell_colour(first) != cell_colour(replace(first, health=100))
    _key(viewer, pygame.K_a)
    assert viewer.cell_phase == 0


def test_dashboard_refresh_and_genetic_distributions(observations, monkeypatch):
    viewer, first, second = observations
    calls = []
    from aether.visualization import dashboard
    original = dashboard.calculate_population_stats

    def summarize(cells):
        calls.append(len(cells))
        return original(cells)

    monkeypatch.setattr(dashboard, "calculate_population_stats", summarize)
    dashboard_view = PopulationDashboard()
    dashboard_view.draw(viewer.screen, viewer.cells, 1, viewer.population_key)
    dashboard_view.draw(viewer.screen, viewer.cells, 1, viewer.population_key)
    assert calls == [2]
    first.energy = 79
    viewer.notify_population_changed()
    dashboard_view.draw(viewer.screen, viewer.cells, 1, viewer.population_key)
    assert calls == [2, 2] and dashboard_view.stats["energy"] == (79 + second.energy) / 2
    assert tuple(field.name for field in fields(Genome)) == GENES
    wrap = [replace(first, genome=Genome(pigment_hue=0.99)), replace(second, genome=Genome(pigment_hue=0.01))]
    values = gene_distribution(wrap, "pigment_hue")
    assert values.mean == pytest.approx(0) and values.deviation < 0.02
    assert values.counts[0] == values.counts[-1] == 1
    assert sum(gene_distribution([], "size").counts) == 0 and display_value(None) == "—"
    identical = gene_distribution([first, second], "size")
    assert identical.deviation == 0 and max(identical.counts) == 2
    assert build_colour_scale([first, second], "Generation", "size").colour(first) != build_colour_scale(
        [first, second], "Generation", "size").colour(second)


def test_dashboard_genetics_controls_and_font_reuse(observations):
    viewer, first, _ = observations
    viewer.selected_cell = first
    _key(viewer, pygame.K_d)
    _, _, buttons = viewer.dashboard._layout(viewer.screen, viewer.ui_scale)
    _click(viewer, buttons["genetics"].center)
    viewer.draw()
    cached = viewer.dashboard.fonts
    histogram = viewer.dashboard.distributions[viewer.dashboard.gene]
    viewer.draw()
    assert viewer.dashboard.fonts is cached
    assert viewer.dashboard.distributions[viewer.dashboard.gene] is histogram
    _click(viewer, buttons["gene2"].center)
    assert viewer.dashboard.gene == "pigment_brightness"
    _click(viewer, buttons["colour"].center)
    assert not viewer.dashboard_open and viewer.selected_cell is first
    viewer.draw()
    assert viewer._colour_scale.gene == "pigment_brightness"


def test_extended_zoom_bounds_and_cursor_anchor(observations):
    viewer, _, _ = observations
    viewer.zoom_at(viewer.map_area.center, 4)
    pointer = (viewer.map_area.centerx + 60, viewer.map_area.centery + 25)
    rect = viewer.map_rect()
    before = ((pointer[0]-rect.x)/rect.width, (pointer[1]-rect.y)/rect.height)
    viewer.zoom_at(pointer, 1)
    rect = viewer.map_rect()
    after = ((pointer[0]-rect.x)/rect.width, (pointer[1]-rect.y)/rect.height)
    assert before == pytest.approx(after, abs=0.001)
    viewer.zoom_at(pointer, 88)
    assert viewer.zoom == 16
    viewer.pan.update(1e6, -1e6)
    viewer.clamp_pan()
    assert viewer.map_rect().contains(viewer.map_area)
