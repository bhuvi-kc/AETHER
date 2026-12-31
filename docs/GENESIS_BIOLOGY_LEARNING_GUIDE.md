# Following a ProtoCell through one hour

Start with two questions. Which numbers can change while we watch a cell? Which function has permission to change each one? This guide follows those decisions from a TOML file to a moving cell on the screen. Source paths below are relative to `src/aether` unless specified.

## 1. Get a small experiment running

Install the project using the [README](../README.md). Start an interactive Python session with `.\.venv\Scripts\python.exe` and try this.

```python
from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.organisms.physiology import calculate_physiology

cfg = WorldConfig(width=64, height=48, seed=42)
sim = Environment.founded(cfg)
cell = sim.population[0]
print(cell.cell_id, cell.genome, cell.phenotype)
before = calculate_physiology(cell)
position = cell.position
sim.step()
print(position, cell.position, cell.age)
print(before, calculate_physiology(cell))
print(sim.ledger)
```

The tuple in `position` records the two old coordinates. The variable `cell` still points at the same mutable object. If the cell rests, its coordinates can agree before and after the hour. Check its age, energy or command to understand the difference. In this example changing the number of samples does not resize the physical world. Default terrain tiles are now 8 SU wide and approximately 10.67 SU high.

## 2. Read the modules in dependency order

```mermaid
flowchart TD
    CFG[WorldConfig and organism settings] --> ENV[Environment.founded]
    ENV --> W[World, resources and clock]
    ENV --> POP[generate_population]
    POP --> C[ProtoCell and Activity]
    G[Genome] --> P[express_genome]
    P --> PH[calculate_physiology]
    C --> PH
    W --> B[advance_biology]
    C --> B
    PH --> M[metabolize_tile]
    B --> M
    M --> D[excrete and survive]
    D --> A[explore]
    A --> F[move]
    F --> C
    C --> V[Viewer and dashboard]
    C --> S[Snapshot]
    W --> S
```

### Configuration and creation

- **`organisms/settings.py`** defines six frozen, slotted dataclasses. A dataclass creates the constructor and comparisons from annotated fields. Frozen objects reject assignments. Slots restrict attribute names. In `__post_init__` a new object checks ranges, ordering and types before the simulation sees it. Python considers a Boolean a kind of integer, so checks for counts use `type(value) is int`.
- **`environment/config.py`** registers the classes in `SECTIONS` and adds keyword-only fields to `WorldConfig`. A default factory constructs an omitted section. `WorldConfig.from_mapping` checks key names, then calls each section constructor. `to_mapping` performs the reverse operation for a snapshot. The root **`configs/default.toml`** provides editable examples. The [metabolism table](METABOLISM.md), [physiology table](PHYSIOLOGY.md) and [movement table](MOVEMENT.md) include ranges and units.
- **`environment/simulation.py`** owns the simulation clock. Its `Environment.founded` constructor builds a world, calls `generate_population` once and attaches that list. A low-level `Environment(world, cfg, cells)` accepts a custom population. Omitting cells there leaves an empty environment, useful for the existing weather tests. The arrays `waste` and `overflow` start at zero. Each has one float64 number per tile, so a 512² array uses 512 × 512 × 8 = 2 MiB.
- **Existing `environment/world.py`, `resources.py` and `space.py`** supply terrain, soil and geometry. Fertility times density times physical tile area gives soil capacity. Regeneration approaches capacity and diffusion exchanges stock along edges. The integration leaves these algorithms intact. It promotes the mutable nutrient stock to double precision so fractional debits survive ordinary calculations.

### Inheritance and state

**`organisms/genome.py`** and **`population.py`** already provide immutable inherited data and deterministic founding. Independent NumPy streams tagged 301 and 302 separate physical placement from gene variation. Sampling ground sites without replacement gives distinct initial tiles. A water-only world has no eligible founders. Diversity zero supplies G0.

**`organisms/phenotype.py`** maps genes to physical traits. For the size gene g, natural diameter is 2 raised to 2(g − 0.5). Thus 0, 0.5 and 1 give 0.5, 1 and 2 SU. A sphere has area πD² and volume πD³/6. Dividing each by its ancestral value leaves D² and D³. Doubling D gives four times the area but eight times the biomass. Exchange potential per biomass therefore falls by half for the same permeability. This is one reason that bigger founders do not gain a universal advantage.

The existing storage calculation reserves 30% for structure and normalizes three weights into the remaining 70%. Energy and water weights start at 0.25 and 0.30 and use the same exponential mapping as diameter on their respective storage genes. The nutrient weight stays 0.15. Multiply each reference capacity by relative volume and its expressed fraction divided by its reference fraction. A larger energy weight competes for the same internal volume. Founders begin with the same **fractions** of those capacities. G0 starts with 50 E, 80 H and 10 N.

New inherited efficiency multipliers use 0.5 + gene. This gentler linear mapping stays positive, returns one at G0 and limits each factor to 0.5–1.5. The function `express_genome` also computes speed and travel cost factors. The phenotype cache key is an immutable genome. Multiplying by the world's adjustable rate later lets the same genotype be used under different settings.

**`organisms/cell.py`** keeps reserves, age, health and position in `ProtoCell`. The new `Activity` stores the controller's memory and the latest measured rates. The line below creates a separate instance per cell.

```python
activity: Activity = field(default_factory=Activity)
```

Sharing one instance would let one organism's turn change another's command. No new gene is needed. Health still determines `is_alive`.

## 3. Read a condition, then plan a change

**`organisms/physiology.py`** builds a fresh frozen `Physiology`. This is a snapshot of calculated values at one instant. Read it again after a transfer. Caching by cell ID would give an obsolete reading after the first change in reserves.

Take G0 with N = 12, W = 5. Shared capacity C is 20. One waste unit occupies one slot. The effective nutrient capacity is 15 and nutrient saturation is 12/15 = 80%. Total occupancy is 17/20 = 85%. Free storage is 3. Waste saturation is 25%. Waste concentration is 5/1 = 5, under the genetic tolerance of 10. Pressure is max(0, 5/10 − 1) = 0. A cell with twice the volume would have half this concentration for the same amount. [Physiology](PHYSIOLOGY.md) covers the remaining readings.

For a prospective waste input, `allocate_waste` calculates a frozen `WasteAllocation` with six fields. Evaluate these independent cases.

| Starting N | Starting W | Add W | Accepted | Rejected | Final N | Displaced N |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 18 | 0 | 2 | 2 | 0 | 18 | 0 |
| 18 | 0 | 5 | 5 | 0 | 15 | 3 |
| 18 | 0 | 25 | 20 | 5 | 0 | 18 |
| 12 | 5 | 7 | 7 | 0 | 8 | 4 |

For the final row, only 15 W can still fit. All seven requested units fit. The resulting W = 12 leaves eight slots for N. The pure function does not yet know the local soil stock. **`organisms/metabolism.py`** contains `store_waste`, which applies the result exactly once. If the tile can accept 1.5 N, 2.5 N enter inert overflow. A second transfer must calculate a new plan using the updated state. This separation makes it possible to test a decision without constructing a whole environment.

## 4. Follow a tick through the engine

```mermaid
flowchart TD
    A[Environment.step] --> E[Weather, lakes, regeneration and diffusion]
    E --> G[Group living cells by tile]
    G --> U[Calculate requests and share soil nutrients]
    U --> H[Water exchange and feasible conversion]
    H --> W[Allocate waste and route displaced nutrients]
    W --> X[Passive then active excretion]
    X --> M[Maintenance, stress, age and damage]
    M --> L{Health above zero?}
    L -- No --> C[Retain corpse and reserves]
    L -- Yes --> R[Pay for eligible repair]
    R --> B[Survivors issue commands and travel]
    C --> S{Another substep?}
    B --> S
    S -- Yes --> G
    S -- No --> F[Publish tick ledger]
```

**`organisms/biology.py`** implements this order in `advance_biology`. Each environment step has a fixed length. For a 2.5 h tick with a maximum 1 h biological step, ceiling division gives three equal 5/6 h steps. Equal steps avoid a special tiny final update. Weather is sampled once for that tick. Reducing the maximum biological step changes the numerical approximation. Changing playback speed leaves dt alone.

The existing scheduler `Environment.advance` collects real seconds × speed × 2 in a credit account. Each whole credit buys one tick. Pause stops that collection. The period key calls `step` once while paused. A four-tick cap drops real-time backlog after a long stall. Compare reproducibility at equal tick counts because a slow computer can finish fewer ticks during the same wall time.

Cells are sorted by ID to give repeatable addition order, then grouped in a dictionary keyed by (row, column). A resident list contains references to the actual objects. Movement happens after the tile loop, so a cell cannot eat again in its destination during the same substep. The existing spatial hash would help with a radius query. Here each organism has exactly one source tile, so the dictionary already performs the lookup we need.

### A shared meal

In `share_nutrients`, two G0 cells with room request 0.48 N each in one hour. A unit-area tile with plenty in store can release 0.75 N in that time. Both receive 0.48 × (0.75/0.96) = 0.375. Debit 0.75 once. Debiting one request before inspecting the second would award 0.48 and 0.27 based on list order. The test with unequal demands also rules out an equal split. Soil stock is a quantity. Normalized moisture is a separate signal of availability.

At 20 °C and availability 0.5, a G0 cell with sufficient space absorbs 2.4 × 0.5 = 1.2 H. It loses 1.15 × 0.5 = 0.575 H. At higher temperature the loss multiplier rises. Both terms scale with membrane permeability times relative area. Record the two flows even when their net effect is small.

### A complete conversion

Suppose a G0 cell has 50 E, 18 N and 2 W immediately before conversion. Its shared compartment is full. It can still react because the conversion consumes N first. The four upper bounds for a one-hour step are 18 N, 0.38 N of throughput, (100 − 50)/5 = 10 N of energy space and (20 − 2)/1.25 = 14.4 N of waste headroom. The minimum is 0.38.

1. Consume 0.38 N, leaving 17.62.
2. Produce 0.475 W. The resulting 2.475 W leaves 17.525 nutrient slots.
3. Return 0.095 N to soil or overflow. The initial 18 N equals 17.525 retained + 0.38 reacted + 0.095 displaced.
4. Credit 1.90 E. This reaction ends at 51.9 E before excretion and maintenance.

With a waste yield of 1, every waste slot would be freed by the substrate itself. The default extra bulk is a deliberate hypothesis that activates displacement. With an energy reserve of 99.5 E the energy constraint instead allows just 0.1 N. Debiting 0.38 and clamping the resulting energy would lose substrate. This is why `convert` determines feasibility first.

### Waste, costs and damage

**`organisms/excretion.py`** samples the outside concentration before anyone on the tile expels waste. If G0 contains 8 W and the external concentration is 2, the passive release in one hour is 0.025 × (8 − 2) = 0.15 W. The remaining 7.85 exceeds the 6.5 activation threshold. If energy permits, 0.6 W leave actively at a first cost of 0.05 + 0.6 × 0.65 = 0.44 E. The next consecutive active step omits the fee. With only 0.18 E at event start the affordable amount is (0.18 − 0.05)/0.65 = 0.2 W. Depleted energy or an empty reservoir cannot create a fee on its own.

**`organisms/survival.py`** samples condition after maintenance. G0 at 6 E has saturation 0.06. The starvation stress is 1 − 0.06/0.12 = 0.5. Its damage rate is 0.5 × 2 = 1 health/h. Dehydration uses an independent fraction. Toxicity uses concentration relative to tolerance. Temperature genes interpolate a centre and a half-width in °C. [Physiology](PHYSIOLOGY.md) gives a worked thermal example. Damage accumulates before repair. G0 at 99.9 health with sufficient reserves pays 0.15 E to heal the missing 0.1. A cell at zero health cannot enter the repair or movement branches. Its final stores remain in the inventory.

**`organisms/accounting.py`** separates a stock (how much exists) from a flux (how much moved during the tick). `Ledger.add` combines like fields across ticks. `Inventory.residuals` compares measured changes with predicted changes. The [accounting lab](RESOURCE_ACCOUNTING.md) shows the exact sampling points. If you sample before regeneration and ignore its production, the soil check will report real regrowth as an error. Adding energy and water residuals could also hide two different bugs.

## 5. From a command to a continuous path

**`organisms/behaviour.py`** issues a persistent `MotorCommand` with `explore`. Randomness is limited to decisions. The seed string includes the world seed, identity and a saved event number. A given event gets the same private stream even if a different cell dies. Rest periods and curved runs last several steps. Contact with a barrier induces a turn. There is no comparison of nearby resources. This limited baseline is useful for observing how much a controller actually buys in a later experiment.

**`organisms/movement.py`** converts a command into `Travel`. The main ideas in `move` are visible in these lines.

```python
cell.orientation = (cell.orientation + command.turn * cfg.turn_rate * dt) % tau
ux, uy = cos(cell.orientation), sin(cell.orientation)
distance, state.blocked = _clearance(cell, env, ux, uy, limit, *tile)
x, y = cell.x + ux * distance, cell.y + uy * distance
```

A full turn is τ = 2π radians. At 0 radians, cosine is 1 and sine is 0, so x increases. At π/2, y increases. At π/4 the components are each approximately 0.707. Multiplying both by 2 SU gives about 1.414 SU along each axis. Pythagoras returns √(1.414² + 1.414²) ≈ 2 SU. Simply adding 2 to each axis would make diagonal motion too fast.

A G0 cell at full throttle on slope 0.05 has resistance 1 + 14 × 0.05 = 1.7. Its request is 0.82 SU in one hour. Resistance allows about 0.482 SU and raises the cost to 1.224 E/SU. With only 0.245 E it can afford approximately 0.20 SU. A coast 0.1 SU away reduces the achieved distance further. Only the actual distance is billed. See [Movement](MOVEMENT.md) for the scaling and boundary assumptions.

### Why an endpoint test fails

```mermaid
flowchart LR
    A[Start at x 1.5] --> B[Dry tile x 2]
    B --> C[Water tile x 3]
    C --> D[Desired endpoint x 4.5]
```

Both endpoints in this example are dry. A jump to the endpoint would cross water. The algorithm in `_clearance` visits the boundaries at 2 and 3 and stops just before 3. It determines the next vertical crossing by dividing the remaining horizontal gap by ux, and similarly for uy. A zero component has an infinite crossing distance. Check the nearer crossing first. A tie requires checks on both sides of the corner. This visits only tiles crossed by the segment. A simple fixed number of intermediate samples could miss a thin channel.

For a 120 × 60 SU world on a 12-column, 3-row grid, a tile is 10 × 20 SU. `Space.grid_index(35, 44, (3, 12))` on that space returns row 2 and column 3. The limits are half-open, so x = 120 is already outside. The position stays continuous between crossings. Grid resolution changes the sampled terrain, while the same motion on uniform terrain remains in SU.

## 6. Restore the next decision

**`persistence/schema.py`** defines the accepted typed arrays and field checks. Version 3 adds an Activity record after the genome. A counter without the command and its remaining duration would lose the middle of a curved run. A missing excretion flag would charge another fee. The phenotype follows from the genome and a physiology reading follows from current reserves, so neither needs an archive entry.

**`persistence/save.py`** validates the clock, population and stores, writes to a temporary file beside the target, flushes the data and calls `os.replace`. An interruption before replacement preserves the previous file. **`persistence/load.py`** checks the manifest and exact member list before rebuilding the static world and verifying its fingerprint. It promotes earlier float32 stocks and adds empty pools. Version 1 predates genomes. Version 2 contains them and can predate expressed founder sizes. The [migration rules](PERSISTENCE.md) distinguish those founders from an already expressed population. Loaded objects share one attached list in a normal running snapshot.

Exercise the example in that document, then omit one time step on the restored side. The difference illustrates why identical seeds alone cannot restore an ongoing simulation.

## 7. Watch without changing the experiment

- **`visualization/viewer.py`** calls the same scheduler as a headless run. `attach_environment` installs the restored world. `track_selection` computes the current tile and camera pan from the selected cell, leaving its coordinates intact. The trail is a deque with a maximum length of 48. The map projection already serves both drawing and picking.
- **`visualization/cell_inspector.py`** reads live capacities and rates in `CellInspector.rows`. The bars display fractions. A value of 60 E can indicate a full small cell or a nearly empty large one. The inherited pigment and decorative microscope structures still come from the existing renderer.
- **`visualization/dashboard.py`** keeps retained age and generation summaries. It averages individual saturations over living cells. Taking the ratio of sums would give a larger cell more weight. Death cause counts are inclusive. The existing revision key updates these readings when ticks advance.
- **`visualization/palette.py`** maps waste per SU² into a fixed colour ramp. A fixed scale makes two dates comparable. The top colour saturates at 3 W/SU² while the underlying amount can continue increasing. The Habitat location panel shows the actual amount in that tile.

## 8. Test one invariant at a time

The following files live in the repository's `tests` directory. Try running one with `python -m pytest -q tests/test_movement.py` in the project environment.

| File | Design of the check |
| --- | --- |
| test_physiology.py | Freeze a reading, change reserves, then obtain a new one. Compare G0 with a known volume ratio. |
| test_waste.py | Parameterize eight independent rows and test pre-existing waste, rejection and purity. |
| test_excretion.py | Reverse the gradient, split a paid event across half-hours and exhaust energy. |
| test_metabolism.py | Reverse competitors, vary expansion around one, fill the soil, and inject an accounting error. |
| test_survival.py | Isolate each damage term, combine two terms and retain a deep copy of the corpse. |
| test_movement.py | Use uniform synthetic ground for exact motion, then insert a narrow barrier or a diagonal corner. |
| test_biology_integration.py | Compare clocks at different speeds, reverse populations and check per-store residuals over repeated updates. |
| test_biology_persistence.py | Save mid-run, compare every subsequent object and array, construct older-format fixtures and corrupt individual fields. |
| test_biology_viewer.py | Feed Pygame events, compare against a headless twin and attach a restored environment at three display sizes. |

Use exact comparison when replaying identical operations. Use `pytest.approx` for computed decimal expectations such as 0.1 + 0.2. A deep copy is important for a nested mutable `Activity`. A shallow copy can keep a reference to the same controller and conceal a mutation.

**`scripts/audit_biology.py`** runs longer experiments. Compare 10th, 50th and 90th percentiles rather than relying on a single average. The median can look healthy even when a minority is starving. Percentiles describe survivors, so read them beside counts. For timing, separate environmental arrays, biology, complete tick and a fresh viewer draw. Sorting has an O(N log N) upper bound. Grouping and the usual per-cell updates are linear, plus the number of grid boundaries traversed. The environment also pays for its whole grid. A large population can exceed a real-time budget without changing the simulated duration of an hour.

Next, read [the measured outcomes](GENESIS_BIOLOGY_PROGRESS.md). A useful follow-up is to compare the same configured extents at two grid resolutions and observe how per-tile release limits affect access. Keep the movement test on flat ground separate from terrain generation. Otherwise differences in the coastline can masquerade as a change to speed.
