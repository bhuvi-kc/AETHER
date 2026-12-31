"""Continuous straight-line travel across a rectangular terrain grid."""
from dataclasses import dataclass
from math import cos, hypot, inf, isclose, sin, tau
from typing import TYPE_CHECKING

from .cell import ProtoCell
from .physiology import nonnegative

if TYPE_CHECKING:
    from aether.environment.simulation import Environment


@dataclass(frozen=True, slots=True)
class MotorCommand:
    throttle: float
    turn: float

    def __post_init__(self) -> None:
        if (type(self.throttle) not in (int, float) or not 0 <= self.throttle <= 1
                or type(self.turn) not in (int, float) or not -1 <= self.turn <= 1):
            raise ValueError("Expected throttle in [0,1] and turn in [-1,1]")


@dataclass(frozen=True, slots=True)
class Travel:
    requested: float
    distance: float
    cost: float
    blocked: bool


def _clearance(cell: ProtoCell, env: "Environment", ux: float, uy: float, limit: float,
               row: int, col: int) -> tuple[float, bool]:
    """Walk grid crossings in order of distance. Check both neighbours at corners."""
    rows, cols = env.world.soil.ground.shape
    dy, dx = env.spacing
    sx, sy = (1 if ux > 0 else -1), (1 if uy > 0 else -1)

    def clear(r: int, c: int) -> bool:
        return 0 <= r < rows and 0 <= c < cols and env.terrestrial((r, c))

    while True:
        tx = ((col + (sx > 0)) * dx - cell.x) / ux if ux else inf
        ty = ((row + (sy > 0)) * dy - cell.y) / uy if uy else inf
        crossing = min(tx, ty)
        if crossing > limit:
            return limit, False
        corner = isclose(tx, ty, rel_tol=1e-12, abs_tol=1e-14)
        if corner and (not clear(row, col + sx) or not clear(row + sy, col)):
            break
        if corner or tx < ty:
            col += sx
        if corner or ty < tx:
            row += sy
        if not clear(row, col):
            break
    # Stop just inside the last valid tile, including for a half-open world edge.
    return max(0.0, crossing - min(dx, dy) * 1e-8), True


def move(cell: ProtoCell, command: MotorCommand, env: "Environment", dt: float) -> Travel:
    nonnegative(dt)
    if not dt or not cell.is_alive:
        return Travel(0, 0, 0, False)
    cfg = env.config.movement
    p = cell.phenotype
    requested = command.throttle * cfg.max_speed * p.speed_factor * dt
    space = env.world.space
    shape = env.world.soil.ground.shape
    tile = space.grid_index(cell.x, cell.y, shape)
    state = cell.activity
    state.blocked = not env.terrestrial(tile)
    state.speed = 0.0
    if state.blocked:
        return Travel(requested, 0, 0, True)
    cell.orientation = (cell.orientation + command.turn * cfg.turn_rate * dt) % tau
    if not requested or not cell.energy:
        return Travel(requested, 0, 0, False)

    # Local slope already measures elevation change per SU. Sample at substep start.
    resistance = 1 + cfg.slope_resistance * float(env.world.terrain.slope[tile])
    cost_per_su = cfg.cost_per_su * p.travel_cost_factor * resistance
    limit = min(requested / resistance, cell.energy / cost_per_su)
    ux, uy = cos(cell.orientation), sin(cell.orientation)
    distance, state.blocked = _clearance(cell, env, ux, uy, limit, *tile)
    x, y = cell.x + ux * distance, cell.y + uy * distance
    if not space.contains(x, y) or not env.terrestrial(space.grid_index(x, y, shape)):
        # Defensive guard for rounding at nearly parallel boundaries.
        state.blocked = True
        return Travel(requested, 0, 0, True)
    travelled = hypot(x - cell.x, y - cell.y)
    cost = min(cell.energy, travelled * cost_per_su)
    cell.energy -= cost
    cell.x, cell.y = x, y
    state.speed = travelled / dt
    return Travel(requested, travelled, cost, state.blocked)
