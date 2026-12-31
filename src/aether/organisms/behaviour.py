"""Temporary open-loop exploration. No sensing or targeting."""
from random import Random

from .cell import ProtoCell
from .movement import MotorCommand
from .settings import MovementConfig


def explore(cell: ProtoCell, seed: int, dt: float, cfg: MovementConfig) -> MotorCommand:
    state = cell.activity
    if dt <= 0 or not cell.is_alive:
        return MotorCommand(0, 0)
    if state.remaining <= 0 or state.blocked:
        # A versioned string seed gives an independent reproducible stream per event.
        rng = Random(f"aether/explore/1/{seed}/{cell.cell_id}/{state.event}")
        state.event += 1
        state.remaining = cfg.event_hours * rng.uniform(.5, 1.5)
        if state.blocked:
            # Keep turning the same way while touching a barrier.
            state.turn = 1.0 if state.turn >= 0 else -1.0
            state.throttle = .65
            state.remaining = dt
        elif rng.random() < cfg.rest_probability:
            state.turn = state.throttle = 0.0
        else:
            state.turn = rng.uniform(-cfg.turn_fraction, cfg.turn_fraction)
            state.throttle = rng.uniform(.55, 1.0)
    state.remaining = max(0.0, state.remaining - dt)
    return MotorCommand(state.throttle, state.turn)
