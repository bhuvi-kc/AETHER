import numpy as np
import pygame
import pytest

from aether.environment.config import HydrologyConfig, WorldConfig
from aether.environment.world import generate_world
from aether.visualization.palette import LAKE_COLOR, OCEAN_COLOR, ViewMode, map_pixels
from aether.visualization.viewer import Viewer


@pytest.fixture
def display(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.init()
    pygame.font.init()
    yield
    pygame.quit()


def test_map_modes_render_world_fields():
    config = WorldConfig(width=105, height=78, hydrology=HydrologyConfig(river_threshold=15))
    world = generate_world(config)
    water = world.hydrology
    assert water.ocean.any() and (water.lake_id > 0).any() and water.river.any()
    results = [map_pixels(world, config.sea_level, mode) for mode in ViewMode]
    for pixels in results:
        assert pixels.shape == (78, 105, 3)
        assert pixels.dtype == np.uint8
    colors = results[list(ViewMode).index(ViewMode.WATER)]
    assert (colors[water.ocean] == OCEAN_COLOR).all()
    assert (colors[water.lake_id > 0] == LAKE_COLOR).all()
    assert len({pixels.tobytes() for pixels in results}) == len(ViewMode)


def test_hydrology_modes_inspection_and_sidebar_fit_after_resizing(display, monkeypatch):
    config = WorldConfig(width=106, height=70, hydrology=HydrologyConfig(river_threshold=12))
    screen = pygame.display.set_mode((1080, 700), pygame.RESIZABLE)
    viewer = Viewer(screen, config)
    viewer.zoom_at(viewer.map_area.center, 2)
    viewer.pan.update(6, -3)
    y, x = np.unravel_index(viewer.world.hydrology.lake_depth.argmax(), (config.height, config.width))
    assert viewer.world.hydrology.lake_depth[y, x] > 0
    viewer.selected = (x, y)
    previous_zoom = viewer.zoom
    original_text = viewer.text

    def check_text(value, left, top, *, font=None, **options):
        bounds = pygame.Rect((left, top), (font or viewer.body_font).size(value))
        assert viewer.screen.get_rect().contains(bounds), value
        if top >= viewer.panel_area.top:
            assert viewer.panel_area.contains(bounds), value
        original_text(value, left, top, font=font, **options)

    monkeypatch.setattr(viewer, "text", check_text)

    for size in ((640, 480), (1366, 768), (1920, 1080)):
        viewer.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        viewer.handle_event(pygame.event.Event(pygame.WINDOWSIZECHANGED))
        assert viewer.zoom == previous_zoom and viewer.pan == (6, -3)
        assert viewer.selected == (x, y)
        assert viewer.panel_area.contains(viewer.regenerate_button)
        rect = viewer.map_rect()
        assert rect.width == pytest.approx(rect.height * config.space.width / config.space.height, abs=1.5)
        for number, (mode, button) in enumerate(viewer.mode_buttons.items()):
            viewer.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1 + number))
            assert viewer.mode is mode
            viewer.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=button.center))
            assert viewer.mode is mode
            viewer.draw()


def test_viewer_inspects_the_same_cell_at_different_resolutions(display):
    screen = pygame.display.set_mode((1080, 700), pygame.RESIZABLE)
    config = WorldConfig(width=78, height=61)
    viewer = Viewer(screen, config)
    viewer.zoom_at(viewer.map_area.center, 2)
    viewer.pan.update(8, -4)
    x, y = 36, 26
    for size in ((1366, 768), (1920, 1080)):
        viewer.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        viewer.handle_event(pygame.event.Event(pygame.WINDOWSIZECHANGED))
        rect = viewer.map_rect()
        point = (round(rect.x + (x + 0.5) * rect.width / config.width),
                 round(rect.y + (y + 0.5) * rect.height / config.height))
        viewer.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point))
        assert viewer.selected == (x, y)
