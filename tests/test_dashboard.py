
import pygame

from aether.environment.config import WorldConfig
from aether.organisms.cell import ProtoCell
from aether.visualization.dashboard import (
    calculate_population_stats,
    draw_population_dashboard,
)
from aether.visualization.viewer import Viewer
from test_hydrology_viewer import display


def test_population_counts():
    cells = [
        ProtoCell(cell_id=1, generation=1, x=0, y=0),
        ProtoCell(cell_id=2, generation=2, x=1, y=1),
        ProtoCell(cell_id=3, generation=3, x=2, y=2, health=0),
    ]

    stats = calculate_population_stats(cells)

    assert stats["total"] == 3
    assert stats["living"] == 2
    assert stats["dead"] == 1


def test_average_age_and_generation():
    cells = [
        ProtoCell(cell_id=1, generation=2, x=0, y=0, age=10),
        ProtoCell(cell_id=2, generation=4, x=1, y=1, age=20),
    ]

    stats = calculate_population_stats(cells)

    assert stats["average_age"] == 15
    assert stats["highest_generation"] == 4
    assert stats["average_generation"] == 3


def test_physiology_averages_use_living_cells_only():
    cells = [
        ProtoCell(
            cell_id=1, generation=1, x=0, y=0,
            energy=40, hydration=60, health=80,
        ),
        ProtoCell(
            cell_id=2, generation=1, x=1, y=1,
            energy=60, hydration=80, health=100,
        ),
        ProtoCell(
            cell_id=3, generation=1, x=2, y=2,
            energy=1000, hydration=1000, health=0,
        ),
    ]

    stats = calculate_population_stats(cells)

    assert stats["energy"] == 50
    assert stats["hydration"] == 70
    assert stats["health"] == 90


def test_empty_population():
    stats = calculate_population_stats([])

    assert stats["total"] == 0
    assert stats["living"] == 0
    assert stats["dead"] == 0
    assert stats["average_age"] is None
    assert stats["highest_generation"] is None
    assert stats["average_generation"] is None
    assert stats["energy"] is None


def test_all_cells_dead():
    cells = [
        ProtoCell(cell_id=1, generation=1, x=0, y=0, health=0),
        ProtoCell(cell_id=2, generation=2, x=1, y=1, health=0),
    ]

    stats = calculate_population_stats(cells)

    assert stats["total"] == 2
    assert stats["living"] == 0
    assert stats["dead"] == 2
    assert stats["energy"] is None
    assert stats["hydration"] is None


def test_single_cell_population():
    cells = [
        ProtoCell(
            cell_id=1, generation=5, x=0, y=0,
            age=12, energy=75,
        )
    ]

    stats = calculate_population_stats(cells)

    assert stats["total"] == 1
    assert stats["living"] == 1
    assert stats["dead"] == 0
    assert stats["average_age"] == 12
    assert stats["highest_generation"] == 5
    assert stats["energy"] == 75


def test_dashboard_renders_without_crashing():
    pygame.font.init()
    screen = pygame.Surface((1200, 900))

    cells = [
        ProtoCell(cell_id=1, generation=1, x=0, y=0),
        ProtoCell(cell_id=2, generation=2, x=1, y=1),
    ]

    draw_population_dashboard(screen, cells)


def test_d_key_toggles_dashboard(display):
    screen = pygame.display.set_mode((1080, 700))
    viewer = Viewer(
        screen,
        WorldConfig(width=128, height=96),
    )

    assert viewer.dashboard_open is False

    viewer.handle_event(
        pygame.event.Event(
            pygame.KEYDOWN,
            key=pygame.K_d,
            mod=0,
        )
    )
    assert viewer.dashboard_open is True

    viewer.handle_event(
        pygame.event.Event(
            pygame.KEYDOWN,
            key=pygame.K_d,
            mod=0,
        )
    )
    assert viewer.dashboard_open is False


def test_dashboard_respects_scale():
    pygame.font.init()

    small_screen = pygame.Surface((1200, 900))
    large_screen = pygame.Surface((1200, 900))

    small_screen.fill((0, 0, 0))
    large_screen.fill((0, 0, 0))

    cells = [
        ProtoCell(cell_id=1, generation=1, x=0, y=0),
    ]

    draw_population_dashboard(small_screen, cells, scale=0.75)
    draw_population_dashboard(large_screen, cells, scale=1.25)

    assert (
        pygame.image.tostring(small_screen, "RGB")
        != pygame.image.tostring(large_screen, "RGB")
    )
