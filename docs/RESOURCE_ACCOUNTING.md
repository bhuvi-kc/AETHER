# Transfer accounting

`Ledger` accumulates fluxes across one environmental tick. `Inventory.sample` totals actual stores across all retained cells, including corpses. `after.residuals(before, ledger)` subtracts the expected changes from observed changes. Compare each residual to zero independently.

| Quantity | Expected change during biology |
| --- | --- |
| Soil nutrients | returned − withdrawn |
| Cell nutrients | withdrawn − consumed − displaced |
| Inert nutrient overflow | overflow |
| Displaced nutrient routing | displaced − returned − overflow must equal zero |
| Cell waste | produced_waste − passive − active |
| External waste | passive + active |
| Cell energy | produced_energy − maintenance − excretion_cost − repair_cost − movement_cost |
| Hydration | water_in − water_out |

Environmental stocks store N per tile, already integrated over area. One withdrawn unit becomes one intracellular N. Natural regeneration is an explicit external source. Diffusion redistributes soil N. Sample **after** the abiotic phase to isolate biology. Water uptake draws from an implicit hydrologic supply described by normalized moisture. Drying is a sink. The index itself is never debited. Waste and overflow are separate local float64 arrays, unavailable for uptake. No decomposition occurs. There is no external waste sink or steady-state guarantee. Every increase has a source. No common mass balance is claimed across these distinct currencies.

## Competition

At a tile with area A and stock S, accessible N = min(S, soil_release × A × dt). For requests rᵢ, total demand Q is computed with `math.fsum`. Withdraw min(accessible, Q) once. Each request receives its share rᵢ/Q of that amount, with no withdrawal at Q = 0. A cell cannot consume another's return until the next substep. The canonical cell ID order stabilizes floating-point additions. It has no bearing on priority. For requests 0.48 and 0.96 with supply 0.30, awards are 0.10 and 0.20 in either order.

A huge user-configured world can place more than 10¹⁶ nutrient units on a single tile. A fractional change might disappear when stored in a float64. When the spacing between representable stocks exceeds 1e−12, transfers round down to a multiple of that spacing. Unrepresentable withdrawals remain in soil. Unrepresentable returns enter overflow. Coarse enormous tiles may consequently limit uptake. On ordinary worlds, balances are subject to floating-point roundoff.

## Waste priority

`allocate_waste` accepts min(requested, max(0, C/f − W)) and reports the remainder explicitly. Set W′ = W + accepted and N′ = min(N, max(0, C − fW′)). Displacement is N − N′. `store_waste` applies that plan, returns displaced N up to soil capacity and credits local overflow for the rest. A caller injecting waste must handle rejection. The metabolic reaction computes its maximum feasible amount first.

For C = 20, N = 18 and W = 0, adding 5 W retains 15 N. With only 1 N of soil headroom, the returned amount is 1 and overflow gains 2. Repeating a request on a compartment already containing 20 W cannot produce another nutrient refund.

## Running the diagnostic

```python
from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.organisms.accounting import Inventory
from aether.organisms.biology import advance_biology

sim = Environment.founded(WorldConfig(width=80, height=64))
sim.step_environment()
before = Inventory.sample(sim)
flux = advance_biology(sim)
print(Inventory.sample(sim).residuals(before, flux))
```

This splits one tick for diagnosis. Normal callers use `sim.step()` and read `sim.ledger`. The audit fails on any nonfinite residual or absolute value over 1e−6 in the tested domains. Whole-grid summation error depends on the total stock. Extreme domains require an appropriately scaled tolerance. The test suite deliberately injects an extra energy unit and removes one soil unit to verify both discrepancies appear independently.
