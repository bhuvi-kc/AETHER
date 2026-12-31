# Physiology and survival

These are provisional sandbox equations. Energy E, water H, nutrient N and waste W are separate abstract currencies. All rates use **simulated hours**. The 21 inherited values, G0 and bounded founder sampling are unchanged. A new founder has natural diameter and biomass, 50% E, 80% H, 50% N, 100 health, zero age and zero W.

## From genome to condition

`express_genome` is a cached, immutable mapping from genome to phenotype. Diameter D is measured in simulation units (SU). Relative area is D², relative volume V is D³ and natural mass B is V. Exchange potential X is relative area times membrane permeability. For fully grown founders, X/B is permeability/D. Revisit the use of natural volume, mass and area when adding growth.

`calculate_physiology` takes a fresh reading of the mutable cell. Let Ce, Ch and C denote expressed energy, hydration and shared compartment capacities. With storage factor f = 1, waste occupies fW slots. Energy and hydration have separate protected space.

| Reading | Equation |
| --- | --- |
| Energy, hydration saturation | E/Ce, H/Ch |
| Effective nutrient capacity | max(0, C − fW) |
| Nutrient saturation | N / effective capacity, defined as 0 when no slot exists |
| Shared saturation and free space | (N + fW)/C and max(0, C − N − fW) |
| Waste concentration and saturation | W/V and fW/C |
| Toxicity pressure | max(0, (W/V) / genetic tolerance − 1) |
| Specific exchange | X/B |

Both `Physiology` and `WasteAllocation` are frozen results. Reading them cannot update the cell. Negative or nonfinite reserves, empty geometry and overcapacity raise errors. A 1e−10 absolute allowance on capacities handles floating-point roundoff. Every calculation uses the current reserves. An empty nutrient compartment and one filled entirely with waste both have zero nutrient saturation. Check shared saturation to tell them apart.

## Stress before damage

`calculate_stress` uses live weather in °C. For a gene g in [0,1], interpolate linearly between the two configured endpoints. An ancestral optimum is 15 °C and the tolerated interval is ±15 °C. There is no thermal penalty in this interval.

| `[physiology]` key | Default | Inclusive range and unit |
| --- | ---: | --- |
| energy_threshold, hydration_threshold | 0.12, 0.18 | 0.001–1 of capacity |
| starvation_damage, dehydration_damage | 2, 3 | 0–100 health/h per stress unit |
| toxicity_damage, thermal_damage | 2, 1.25 | 0–100 health/h per stress unit |
| optimum_min, optimum_max | −5, 35 | −100 to 100 °C, ordered |
| tolerance_min, tolerance_max | 6, 24 | 0–100 °C, ordered |
| thermal_span | 20 | 0.001–200 °C of excess for full thermal stress |

Each deprivation stress is max(0, 1 − saturation/threshold). Toxicity uses the uncapped pressure above. Thermal stress is clamp((abs(T − optimum) − tolerance)/thermal_span, 0, 1). Multiply the four stresses by their respective rates, sum and multiply by elapsed hours. E.g. G0 at −10 °C has thermal stress 0.5 and thermal damage 0.625 health/h.

`survive` ages a cell through its final living substep. Damage is applied first. A lethal result clamps health to zero and records all positive damage terms. A corpse retains its reserves and genome indefinitely. Its current activity rates are zero. The dashboard counts each contributing cause once, so the cause counts can sum above recorded deaths. Pre-existing corpses may lack a recorded cause. Survivors can pay for repair as described in [Metabolism](METABOLISM.md). No age limit, respawn, reproduction or decomposition is present.
