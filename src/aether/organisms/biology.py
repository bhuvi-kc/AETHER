"""Run biology on the environmental clock, never on the display clock."""
from math import ceil
from typing import TYPE_CHECKING

from .accounting import Ledger
from .behaviour import explore
from .cell import ProtoCell
from .metabolism import Tile, metabolize_tile
from .movement import move

if TYPE_CHECKING:
    from aether.environment.simulation import Environment


def advance_biology(env: "Environment") -> Ledger:
    cfg = env.config
    ledger = Ledger()
    if not cfg.biology.enabled:
        return ledger
    hours = cfg.clock.tick_hours
    count = ceil(hours / cfg.biology.max_step_hours)
    dt = hours / count
    shape = env.world.soil.ground.shape
    # Canonical addition order for floating point deposits and diagnostics.
    ordered = sorted(env.population, key=lambda cell: cell.cell_id)
    for _ in range(count):
        residents: dict[Tile, list[ProtoCell]] = {}
        for cell in ordered:
            if cell.is_alive:
                tile = env.world.space.grid_index(cell.x, cell.y, shape)
                residents.setdefault(tile, []).append(cell)
        for tile, cells in residents.items():
            metabolize_tile(cells, env, tile, dt, ledger)
        for cell in ordered:
            if cell.is_alive:
                command = explore(cell, cfg.seed, dt, cfg.movement)
                travel = move(cell, command, env, dt)
                ledger.distance += travel.distance
                ledger.movement_cost += travel.cost
    env.biological_hours += hours
    return ledger
