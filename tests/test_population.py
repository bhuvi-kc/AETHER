import numpy as np

from aether.environment.space import Space
from aether.organisms.population import generate_population


def test_population_size():
    ground = np.ones((512, 512), dtype=bool)

    cells = generate_population(ground, Space(), 42)

    assert len(cells) == 500


def test_population_determinism():
    ground = np.ones((512, 512), dtype=bool)

    first = generate_population(ground, Space(), 42)
    second = generate_population(ground, Space(), 42)

    assert first == second


def test_terrestrial_spawning():
    ground = np.zeros((512, 512), dtype=bool)
    ground[100:200, 100:200] = True

    space = Space()
    cells = generate_population(ground, space, 42)

    assert len(cells) == 500

    for cell in cells:
        row, column = space.grid_index(
            cell.x, cell.y, ground.shape
        )

        assert ground[row, column]


def test_empty_world():
    ground = np.zeros((512, 512), dtype=bool)

    cells = generate_population(ground, Space(), 42)

    assert len(cells) == 0