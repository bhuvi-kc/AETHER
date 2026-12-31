# Locomotion and temporary exploration

The controller and the physics meet at `MotorCommand(throttle, turn)`. Throttle is in [0,1], turn in [−1,1]. Commands use continuous SU and simulated hours. Pixel positions, camera zoom and scheduler speed do not enter these equations.

| `[movement]` key | Default | Range and meaning |
| --- | ---: | --- |
| max_speed | 0.82 | 0–1000 SU/h, ancestral free terrain |
| turn_rate | 1.15 | 0–1000 radians/h |
| cost_per_su | 0.72 | (0,1000] energy/SU for G0 |
| slope_resistance | 14 | 0–1000 SU per normalized elevation unit |
| rest_probability | 0.22 | 0–1 per ordinary exploration event |
| event_hours | 5 | 0.1–1000 h, nominal duration |
| turn_fraction | 0.35 | 0–1 of maximum turn during an ordinary event |

## Commands

`explore` creates a private Python Random stream for each decision using the versioned string `aether/explore/1/{seed}/{cell_id}/{event}`. String seeding uses the complete input. The event counter advances once per decision. Spawn, genome, weather and renderer generators remain independent. Event duration is uniformly 0.5–1.5 times event_hours, rounded up to the next substep boundary. A rest issues zero turn and throttle. Otherwise a cell retains throttle in [0.55,1] and signed turn in ±turn_fraction. An obstruction requests one substep at 0.65 throttle and maximum turn, retaining the previous turn sign until clear. No food or habitat search occurs. Extreme user settings such as zero speed or turn can prevent travel.

## Physics

For diameter D, biomass B and genes s and e for speed and movement efficiency, maximum speed is max_speed × (0.5 + s)/√D. The mild size dependence is a provisional stride-frequency assumption. Travel cost per SU is cost_per_su × B/(0.5 + e) × R, with local resistance R = 1 + slope_resistance × slope. Slope already includes physical elevation differences. Moisture is used for physiology only. The model samples slope at substep start. Crossing an entire steep strip in one fast step can therefore underestimate the cost.

Orientation advances by turn × turn_rate × dt modulo 2π. Positive angles turn clockwise because y increases downward. Requested distance is throttle × maximum speed × dt. The travel budget is the lesser of requested/R and energy divided by cost per SU. The same slope both slows travel and raises the cost per achieved SU. Biomass enters the absolute energy bill once. Faster actual travel costs more per hour. Turning and blocked attempts have no separate cost. `Travel` records requested and achieved distance, paid cost and collision. There is no inertia.

## Swept boundaries

`_clearance` walks the grid crossings along the ray (cos θ, sin θ) in physical units. Compare the distance to the next horizontal and vertical grid boundaries. Step into the nearer neighbour and repeat until reaching the travel limit or a blocked boundary. Check both adjacent cells when crossing a corner. Stop just inside the last passable tile using a margin of 1e−8 times the shorter tile side. A final endpoint check protects against floating-point edge cases.

The world has half-open edges and no wrapping. A centre must lie on the original soil ground mask and outside current lakes. Original lake beds stay unsuitable even when dry. A flooded resident remains in place without soil uptake until the water recedes or the cell dies. It retains internal processes and excretion. Organisms may overlap. Only centres collide with terrain. A magnified glyph or a physical rim can visibly extend over water.

The viewer follows actual cell centres with **F**, subject to camera limits. **T** connects up to 48 distinct consecutive observed positions. This optional trail can skip intermediate steps during fast playback and is never saved. It is not a collision trace.
