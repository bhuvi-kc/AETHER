"""Display names and statistics for the existing normalized genome."""

from dataclasses import dataclass

import numpy as np

from aether.organisms.genome import G0


GENE_CATEGORIES = {
    "Morphology": ("size", "membrane_permeability"),
    "Metabolism": ("metabolic_rate", "nutrient_efficiency", "energy_efficiency"),
    "Physiology": ("energy_storage", "water_storage", "waste_tolerance", "repair_efficiency"),
    "Adaptation": ("temperature_optimum", "temperature_tolerance", "water_tolerance"),
    "Locomotion": ("movement_speed", "movement_efficiency"),
    "Sensory": ("sensory_range", "sensory_accuracy"),
    "Reproduction": ("reproduction_threshold", "offspring_investment"),
    "Pigmentation": ("pigment_hue", "pigment_saturation", "pigment_brightness"),
}
GENES = tuple(gene for group in GENE_CATEGORIES.values() for gene in group)


def gene_label(gene: str) -> str:
    return gene.replace("_", " ").capitalize()


@dataclass(frozen=True, slots=True)
class Distribution:
    counts: tuple[int, ...]
    size: int
    mean: float | None
    deviation: float | None
    minimum: float | None
    maximum: float | None
    reference: float


def gene_distribution(cells, gene: str, bins: int = 20) -> Distribution:
    if gene not in GENES:
        raise ValueError(f"Unknown gene {gene!r}")
    values = np.fromiter((getattr(cell.genome, gene) for cell in cells), dtype=float)
    counts = tuple(np.histogram(values, bins=bins, range=(0, 1))[0].tolist())
    reference = getattr(G0, gene)
    if not values.size:
        return Distribution(counts, 0, None, None, None, None, reference)
    if gene == "pigment_hue":
        vector = np.exp(2j * np.pi * values).mean()
        resultant = min(1.0, abs(vector))
        mean = float(np.angle(vector) / (2 * np.pi) % 1) if resultant > 1e-12 else None
        if mean is not None and np.isclose(mean, 1, atol=1e-12, rtol=0):
            mean = 0.0
        deviation = float(np.sqrt(-2 * np.log(resultant)) / (2 * np.pi)) if mean is not None else None
    else:
        mean, deviation = float(values.mean()), float(values.std())
    return Distribution(counts, values.size, mean, deviation, float(values.min()), float(values.max()), reference)
