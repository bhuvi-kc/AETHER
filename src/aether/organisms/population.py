import numpy as np

from aether.environment.space import Space
from aether.organisms.cell import ProtoCell
from aether.organisms.genome import generate_founder_genomes
from aether.organisms.phenotype import express_genome

# Initial resource saturation of founding organisms.
INITIAL_ENERGY_FRACTION = 0.50
INITIAL_HYDRATION_FRACTION = 0.80
INITIAL_NUTRIENT_FRACTION = 0.50

def generate_population(
    ground: np.ndarray,
    space: Space,
    seed: int,
    count: int = 500,
    diversity: float = 1.0,
) -> list[ProtoCell]:

    # Dedicated random stream for spatial placement.
    rng = np.random.default_rng([seed, 301])

    sites = np.flatnonzero(ground)

    selected = rng.choice(
        sites,
        size=min(count, len(sites)),
        replace=False
    )

    # Independent genetic generation.
    genomes = generate_founder_genomes(
        seed=seed,
        count=len(selected),
        diversity=diversity
    )

    rows, columns = ground.shape

    cells = []

    for cell_id, site in enumerate(selected, start=1):
        row, column = divmod(int(site), columns)

        x = (column + rng.random()) * space.width / columns
        y = (row + rng.random()) * space.height / rows

        genome = genomes[cell_id - 1]
        phenotype = express_genome(genome)

        cell = ProtoCell(
            cell_id=cell_id,
            generation=0,

            # Spatial properties
            x=x,
            y=y,
            orientation=rng.uniform(0, 2 * np.pi),

            # Genetics
            genome=genome,

            # Morphology
            diameter=phenotype.natural_diameter,
            biomass=phenotype.natural_biomass,

            # Initial resource reserves
            energy=(
                phenotype.energy_capacity
                * INITIAL_ENERGY_FRACTION
            ),

            hydration=(
                phenotype.water_capacity
                * INITIAL_HYDRATION_FRACTION
            ),

            nutrients=(
                phenotype.nutrient_capacity
                * INITIAL_NUTRIENT_FRACTION
            ),

            # Physiological state
            health=100.0,
            waste=0.0,
            age=0.0,
        )

        cells.append(cell)

    return cells