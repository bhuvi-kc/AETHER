# Simulation persistence

The headless API is in `aether.persistence`. Save between simulation ticks. The target directory must exist.

```python
import numpy as np

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.persistence import load_simulation, save_simulation

cfg = WorldConfig(width=128, height=96)
sim = Environment.founded(cfg)
cells = sim.population
rng = np.random.default_rng(8)
sim.step()

save_simulation("world.aether", sim, generators={"experiment": rng})
snapshot = load_simulation("world.aether")
assert snapshot.population == cells
snapshot.environment.step()
assert snapshot.environment.tick == 2
sim.step()
assert snapshot.population == sim.population
```

## Version 3

`save_simulation(path, environment, population=None, generators=...)` uses the attached population by default. The ZIP contains a JSON manifest with all settings, world fingerprint, clock, fractional scheduler credit, elapsed biological hours, attachment flag, cell records and named NumPy generator states. Each record includes reserves, geometry, age, health, continuous coordinates and heading, a complete 21-gene dictionary and an Activity dictionary. Activity holds the excretion flag, current command, event counter, remaining duration, blockage, death causes and last measured rates. Controller randomness is reconstructed from event identity. Phenotype, physiological readings and per-tick accounting diagnostics are derived or transient.

Eight typed NumPy entries store nutrient stock, moisture, productivity, lake volume, lake overflow, the moisture lake mask, environmental waste and inert nutrient overflow. Nutrient stock and the two biological pools are float64. Saving validates before replacing a file. The 32 MiB JSON limit may bind well before 100,000 cells with full genomes. An attached population cannot be replaced with different cells during save.

The older call pattern `Environment(world, cfg)` with a separate population passed only at save time keeps that population detached during v3 continuation. This preserves the contract of environmental-only callers. To begin simulating such a snapshot, explicitly set `snapshot.environment.population = snapshot.population`. With `Environment.founded(cfg)` the two lists already refer to the same objects. `viewer.attach_environment(snapshot.environment)` restores the current world and resets display caches, selection and trails.

## Earlier files

Versions 1 and 2 used six arrays and float32 nutrient stocks. The loader requires that exact membership and dtype, promotes nutrient stock, and initializes empty environmental waste and nutrient overflow. Biological time and controller state start at zero, with the original environmental clock and cell ages retained. Cells are attached. Version 1 receives G0. Version 2 keeps every saved gene. A non-G0 v2 record matching the old unexpressed founder signature (age 0, E/H/N 50/80/10, W 0, diameter and mass 1) receives its expressed natural geometry and equal relative founder reserves. Other viable records keep their values. Impossible reserves raise `SaveFormatError`. Negative legacy corpse health remains preserved as dead.

`load_simulation(path)` returns a `SimulationSnapshot` with the restored `environment`, `population`, and named `generators`. It checks archive membership and array sizes, schema version, types, shapes, ranges, and the world fingerprint. Static fields, weather at the saved tick, and lake geometry are reconstructed from the saved configuration and state. The loader reads fixed numeric NumPy arrays and JSON directly. An unsupported or malformed snapshot raises `SaveFormatError`. Missing files raise `FileNotFoundError`.

Files are written to a sibling temporary file, flushed, synchronized, and atomically moved over the destination. An interruption before replacement leaves a pre-existing save in place. The API assumes a quiescent simulation during a save and one writer per path. The format currently caps archives at 64 MiB and populations at 100,000 cells.

Restoration is deterministic for an unchanged model and compatible numerical stack. A fingerprint mismatch rejects a snapshot when regeneration differs. The API persists NumPy generators supplied by the caller. Equal sequences of ticks give equal biological results. Playback scheduling still depends on the sequence of real-time `advance` calls. Camera state, display caches and viewer randomness stay outside the headless snapshot.

Run `.\.venv\Scripts\python.exe -m pytest tests/test_persistence.py tests/test_biology_persistence.py` to exercise continuation, migration fixtures, empty populations, corrupted arrays and interrupted writes.
