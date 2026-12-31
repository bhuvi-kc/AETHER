from copy import deepcopy
from dataclasses import replace

import numpy as np
import pygame
import pytest

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.organisms.settings import BiologyConfig
from aether.persistence import load_simulation, save_simulation
from aether.visualization.dashboard import calculate_population_stats
from aether.visualization.palette import ViewMode
from aether.visualization.viewer import Viewer
from test_hydrology_viewer import display


def key(viewer, code):
    viewer.handle_event(pygame.event.Event(pygame.KEYDOWN, key=code, mod=0))


@pytest.mark.parametrize("size", [(640, 480), (1366, 768), (1920, 1080)])
def test_follow_selection_trail_and_identical_headless_results(display, size, tmp_path):
    base = WorldConfig(width=64, height=53, biology=BiologyConfig(initial_population=40))
    cfg = replace(base, genetics=replace(base.genetics, diversity=0))
    viewer = Viewer(pygame.display.set_mode(size), cfg)
    sim = Environment.founded(cfg)
    assert viewer.cells == sim.population
    assert len(viewer.cells) == 40 and all(c.genome == viewer.cells[0].genome for c in viewer.cells)
    cell = min(viewer.cells, key=lambda c: abs(c.x-256) + abs(c.y-256))
    viewer.select_cell(viewer.cell_projection().center(cell))
    assert viewer.selected_cell is cell and not viewer.show_trail
    key(viewer, pygame.K_f)
    key(viewer, pygame.K_t)
    viewer.zoom_at(viewer.map_area.center, 12)
    viewer.inspector.tab = 1
    original = deepcopy(cell)
    for _ in range(60):
        key(viewer, pygame.K_PERIOD)
        sim.step()
    viewer.draw()
    assert 1 < len(viewer.trail) <= 48
    assert cell.position != original.position and viewer.cells == sim.population
    assert viewer.cell_projection().pick(viewer.cells, viewer.cell_projection().center(cell)) is cell
    assert viewer.map_rect().contains(viewer.map_area)
    assert viewer.selected == cfg.space.grid_index(*cell.position, viewer.environment.waste.shape)[::-1]
    assert viewer.follow and viewer.selected_cell is cell
    rows = {name: value for name, value, _ in viewer.inspector.rows(viewer, cell)}
    assert rows["Speed"] == f"{cell.activity.speed:.3f} SU/h" and "/" in rows["Energy"]
    key(viewer, pygame.K_f)
    assert not viewer.follow
    viewer.set_mode(ViewMode.WASTE)
    assert np.ptp(pygame.surfarray.array3d(viewer.map_image)) > 0
    key(viewer, pygame.K_d)
    viewer.draw()
    assert viewer.dashboard.stats == calculate_population_stats(sim.population)
    path = tmp_path / "viewer"
    save_simulation(path, viewer.environment)
    viewer.generate()
    assert viewer.selected_cell is None and not viewer.trail and not viewer.environment.waste.any()
    viewer.attach_environment(load_simulation(path).environment)
    assert viewer.cells == sim.population
    key(viewer, pygame.K_PERIOD)
    sim.step()
    assert viewer.cells == sim.population


def test_death_counts_and_living_fractions():
    sim = Environment.founded(WorldConfig(width=40, height=32, biology=BiologyConfig(initial_population=3)))
    sim.population[0].health = 0
    sim.population[0].activity.death = "toxicity+thermal"
    stats = calculate_population_stats(sim.population)
    assert stats["dead"] == stats["thermal"] == stats["toxicity"] == 1
    assert stats["energy_saturation"] == .5 and stats["hydration_saturation"] == pytest.approx(.8)
    assert stats["speed"] == 0 and stats["waste_saturation"] == 0
