# Metabolism and excretion

These coefficients tune a sandbox. They are provisional and have no empirical calibration. [Experiment results](GENESIS_BIOLOGY_PROGRESS.md) give the observation window. Symbols follow [Physiology](PHYSIOLOGY.md). The [resource ledger](RESOURCE_ACCOUNTING.md) defines pools, units and balance checks.

## Settings and units

All numeric ranges include both endpoints unless a parenthesis excludes one. Tables can be omitted from older TOML files. Defaults live in `organisms/settings.py` and are mirrored in `configs/default.toml`. Unknown options and nonfinite rates are rejected.

| Table and key | Default | Range and meaning |
| --- | ---: | --- |
| genetics.diversity | 1 | 0–2, multiplier on inherited founder variation |
| biology.enabled | true | Boolean. False freezes the seeded cells and biological clock |
| biology.initial_population | 500 | Integer 0–100000, capped by distinct ground sites |
| biology.max_step_hours | 1 | 0.1–1 h, upper bound per biological subdivision |
| metabolism.nutrient_uptake | 0.48 | 0–1000 N/h at G0 |
| metabolism.soil_release | 0.75 | 0–1000 N/SU²/h accessible to residents |
| metabolism.water_uptake | 2.4 | 0–1000 H/h at full availability |
| metabolism.water_loss | 1.15 | 0–1000 H/h at 20 °C on dry ground |
| metabolism.conversion_rate | 0.38 | 0–1000 N per reference mass per hour |
| metabolism.energy_yield | 5 | (0,1000] E/N |
| metabolism.waste_yield | 1.25 | 0–1000 W/N |
| metabolism.maintenance | 1.15 | 0–1000 E per reference mass per hour |
| metabolism.repair_rate | 0.25 | 0–1000 health/h |
| metabolism.repair_cost | 1.5 | (0,1000] E per health point at G0 |
| metabolism.repair_threshold | 0.40 | 0–1 required saturation of both E and H |
| excretion.passive_coefficient | 0.025 | 0–1000 reference exchange volumes/h |
| excretion.activation_threshold | 0.65 | 0–10 times genetic waste tolerance |
| excretion.active_rate | 0.60 | 0–1000 W/h per cell |
| excretion.energy_cost | 0.65 | (0,1000] E/W |
| excretion.activation_cost | 0.05 | 0–1000 E per event |

## One environment tick

1. `Environment.step_environment` advances weather, lake levels, soil moisture, regeneration and diffusion using the original equations. Temperatures are in °C. Soil stocks are promoted to float64 before transfers.
2. `advance_biology` divides tick_hours into ceil(tick_hours/max_step_hours) equal durations dt. Weather is held fixed within the tick. Group living cells by their current centre tile for each substep.
3. On terrestrial tiles, ration simultaneous nutrient requests. Let m, n, e and r be 0.5 plus the respective metabolic rate, nutrient efficiency, energy efficiency and repair efficiency genes. Each lies in [0.5,1.5] with ancestral value 1. Request min(free space, nutrient_uptake × X × n × dt). The soil access limit represents finite release across a contact area, shared by all residents. [Competition](RESOURCE_ACCOUNTING.md) gives an example.
4. Water availability a is soil moisture, which already incorporates freshwater proximity. Flooded cells have zero access. Absorb min(Ch − H, water_uptake × X × a × dt). Then lose up to water_loss × X × (1 − a) × max(0.25, 1 + (T − 20)/40) × dt, limited to available hydration. This simple temperature response is provisional. Permeability helps uptake and increases drying.
5. Convert stored N to E and W, returning any displaced N. Perform passive and active excretion. Every cell on the tile sees the same external concentration before this substep's releases.
6. Pay min(E, maintenance × B × m × dt). Apply damage from [survival](PHYSIOLOGY.md). A surviving cell with both required reserve fractions can restore at most min(100 − health, repair_rate × dt, E / unit_cost) health, paying unit_cost = repair_cost × B / r per point.
7. After all tiles resolve, survivors explore and [move](MOVEMENT.md). Movement cost affects the following stress reading. Rebuild groups at the next substep. The last substep supplies the displayed activity rates. The ledger covers the entire tick.

## Why conversion can displace nutrients

Let y = energy_yield × e and w = waste_yield. The reaction extent q in N is the smallest of the following limits.

- Available N.
- conversion_rate × B × m × n × dt.
- Remaining energy space divided by y.
- (C/f − W) / w when w is positive. With zero waste yield omit this bound.

Waste has priority over unconverted nutrients. Use the whole remaining waste capacity for the last bound. Subtract q from N first, then allocate q × w W, then credit q × y E. The net demand for extra shared space is q × (fw − 1). With fw ≤ 1 a feasible reaction by itself cannot displace nutrients. With the default 1.25 W/N the products are modelled as bulkier than the substrate, for instance hydrated residues. This is an abstract storage burden. W is not mass and the model does not simulate a chemical reaction or move water into waste. The extra 25% needs review.

## Excretion

External W per tile divided by area assumes one reference exchange volume per SU². This gives compatible units with internal W/V. The passive amount is min(W, passive_coefficient × X × max(0, internal − external) × dt). External contamination can suppress release. It cannot reverse it.

The regulator compares the remaining internal concentration to activation_threshold × genetic tolerance. `excrete(..., request_active=True)` or `False` overrides the regulator. A new event reserves the fee only if energy exceeds the fee and a positive release is possible. Active removal is limited by remaining W, active_rate × dt and (E − fee)/energy_cost. Deduct the fee plus the per-unit charge. Adjacent positive active releases share one fee. Zero release or empty waste ends the event. The threshold may cycle near equilibrium. The event flag survives save/load. Spent energy leaves the model.
