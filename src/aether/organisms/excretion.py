"""Release to the local waste reservoir. No inflow and no nutrient recycling."""
from .accounting import Ledger
from .cell import ProtoCell
from .physiology import nonnegative
from .settings import ExcretionConfig


def excrete(cell: ProtoCell, external: float, dt: float, config: ExcretionConfig,
            ledger: Ledger, *, request_active: bool | None = None) -> float:
    """Return the amount for deposit. A controller can override threshold regulation."""
    nonnegative(dt)
    nonnegative(external)
    if not cell.is_alive or not dt:
        return 0.0
    p, state = cell.phenotype, cell.activity
    gradient = max(0.0, cell.waste / p.relative_volume - external)
    passive = min(cell.waste, config.passive_coefficient * p.exchange_potential * gradient * dt)
    cell.waste -= passive
    if request_active is None:
        request_active = cell.waste / p.relative_volume >= config.activation_threshold * p.waste_tolerance
    fee = 0.0 if state.active else config.activation_cost
    active = 0.0
    if request_active and cell.energy > fee:
        active = min(cell.waste, config.active_rate * dt, (cell.energy - fee) / config.energy_cost)
    if active > 0:
        cost = min(cell.energy, fee + active * config.energy_cost)
        cell.energy -= cost
        ledger.excretion_cost += cost
        cell.waste -= active
    state.active = active > 0 and cell.waste > 0
    state.active_release = active / dt
    state.passive_release = passive / dt
    ledger.passive += passive
    ledger.active += active
    return passive + active
