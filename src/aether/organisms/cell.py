from dataclasses import dataclass, field
from aether.organisms.genome import Genome, G0
from aether.organisms.phenotype import Phenotype, express_genome


@dataclass(slots=True)
class Activity:
    """Regulatory memory, explorer state and last biological substep observations."""
    active: bool = False
    event: int = 0
    remaining: float = 0.0
    throttle: float = 0.0
    turn: float = 0.0
    blocked: bool = False
    speed: float = 0.0
    conversion: float = 0.0
    passive_release: float = 0.0
    active_release: float = 0.0
    death: str = ""


@dataclass(slots=True)
class ProtoCell:

    # Identity
    cell_id: int
    generation: int

    # Physical properties
    x: float
    y: float
    orientation: float = 0.0
    diameter: float = 1.0

    # Internal reserves
    energy: float = 50.0
    hydration: float = 80.0
    nutrients: float = 10.0

    # Physiology
    biomass: float = 1.0
    health: float = 100.0
    waste: float = 0.0

    # Lifetime
    age: float = 0.0

    # Genetics
    genome: Genome = G0
    activity: Activity = field(default_factory=Activity)

    @property
    def phenotype(self) -> Phenotype:
        return express_genome(self.genome)

    @property
    def is_alive(self) -> bool:
        return self.health > 0

    @property
    def radius(self) -> float:
        return self.diameter / 2

    @property
    def position(self) -> tuple[float, float]:
        return self.x, self.y
