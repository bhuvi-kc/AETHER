"""Versioned archive schema and validation shared by save and load."""

from dataclasses import asdict, dataclass, fields, replace
from hashlib import sha256
from math import isfinite
from numbers import Integral, Real

import numpy as np

from aether.environment.simulation import Environment
from aether.environment.space import Space
from aether.environment.world import World
from aether.organisms.cell import Activity, ProtoCell
from aether.organisms.physiology import calculate_physiology
from aether.organisms.survival import CAUSES
from aether.organisms.genome import Genome, G0


VERSION = 3
MANIFEST = "manifest.json"
MAX_METADATA_BYTES = 32 * 1024 * 1024
MAX_POPULATION = 100_000
LEGACY_TYPES = {"nutrients": np.dtype("<f4"), "moisture": np.dtype("<f4"), "productivity": np.dtype("<f4"),
               "lake_volume": np.dtype("<f8"), "lake_overflow": np.dtype("<f8"), "moisture_lake_mask": np.dtype("?")}
ARRAY_TYPES = {**LEGACY_TYPES, "nutrients": np.dtype("<f8"), "waste": np.dtype("<f8"), "overflow": np.dtype("<f8")}
RNG_TYPES = {cls.__name__: cls for cls in (np.random.PCG64, np.random.PCG64DXSM, np.random.MT19937,
                                           np.random.Philox, np.random.SFC64)}
CELL_FIELDS = tuple(
    field.name
    for field in fields(ProtoCell)
    if field.name not in ("genome", "activity")
)

GENOME_FIELDS = frozenset(
    field.name for field in fields(Genome)
)


class SaveFormatError(ValueError):
    """A snapshot did not match the supported format or model."""


@dataclass(slots=True)
class SimulationSnapshot:
    environment: Environment
    population: list[ProtoCell]
    generators: dict[str, np.random.Generator]


def world_fingerprint(world: World) -> str:
    checksum = sha256()
    for values, dtype in ((world.terrain.elevation, "<f8"), (world.hydrology.downstream, "<i8"),
                          (world.hydrology.accumulation, "<f8"), (world.climate.temperature, "<f8"),
                          (world.climate.rainfall, "<f8"), (world.soil.capacity, "<f4"),
                          (world.lakes.stage_volume, "<f8")):
        checksum.update(np.ascontiguousarray(values, dtype=dtype).tobytes())
    return checksum.hexdigest()


def validate_biology(hours: float, attached: bool) -> None:
    if type(hours) not in (int, float) or not 0 <= hours < 2**60 or type(attached) is not bool:
        raise SaveFormatError("Invalid biological clock or attachment")


def _activity(data: dict) -> Activity:
    if not isinstance(data, dict) or set(data) != {f.name for f in fields(Activity)}:
        raise SaveFormatError("Invalid activity fields")
    for name, value in data.items():
        if name in ("active", "blocked"):
            valid = type(value) is bool
        elif name == "death":
            valid = isinstance(value, str) and (not value or value == "+".join(
                cause for cause in CAUSES if cause in value.split("+")))
        elif name == "event":
            valid = type(value) is int and 0 <= value < 2**64
        else:
            lower = -1 if name == "turn" else 0
            upper = 1 if name in ("turn", "throttle") else 1e12
            valid = type(value) in (int, float) and lower <= value <= upper
        if not valid:
            raise SaveFormatError(f"Invalid cell activity: {name}")
    return Activity(**data)


def population_records(population, space: Space) -> list:

    records = []

    for cell in population:

        if not isinstance(cell, ProtoCell):
            raise SaveFormatError(
                "Population must contain ProtoCell objects"
            )

        record = []

        # Serialize numerical attributes.
        for name in CELL_FIELDS:

            value = getattr(cell, name)

            if isinstance(value, Integral) and not isinstance(value, bool):
                record.append(int(value))

            elif isinstance(value, Real) and not isinstance(value, bool):
                record.append(float(value))

            else:
                raise SaveFormatError(
                    f"Invalid ProtoCell attribute: {name}"
                )

        # Serialize genetic information.
        if not isinstance(cell.genome, Genome):
            raise SaveFormatError("Invalid ProtoCell genome")

        record.append(asdict(cell.genome))
        if not isinstance(cell.activity, Activity):
            raise SaveFormatError("Invalid ProtoCell activity")
        record.append(asdict(cell.activity))

        records.append(record)

        if len(records) > MAX_POPULATION:
            raise SaveFormatError(
                f"Population must have at most {MAX_POPULATION:,} cells"
            )

    population_from_records(records, space)

    return records


def population_from_records(
    records: list,
    space: Space,
    version: int = VERSION,
) -> list[ProtoCell]:

    if not isinstance(records, list) or len(records) > MAX_POPULATION:
        raise SaveFormatError("Invalid population records")

    population = []
    identifiers = set()

    for record in records:

        expected_length = len(CELL_FIELDS) + version - 1

        if not isinstance(record, list) or len(record) != expected_length:
            raise SaveFormatError("Invalid ProtoCell record shape")

        # Restore genetic information.
        activity = Activity()
        if version == 3:
            activity = _activity(record[-1])
            record = record[:-1]
        if version in (2, 3):
            genome_data = record[-1]

            if (
                not isinstance(genome_data, dict)
                or set(genome_data) != GENOME_FIELDS
            ):
                raise SaveFormatError("Invalid genome structure")

            try:
                genome = Genome(**genome_data)

            except (TypeError, ValueError, OverflowError) as error:
                raise SaveFormatError(
                    "Invalid genetic values"
                ) from error

            numeric_record = record[:-1]

        elif version == 1:

            # Legacy snapshots predate genetic information.
            genome = G0
            numeric_record = record

        else:
            raise SaveFormatError(
                "Unsupported population format version"
            )

        ident, generation, *values = numeric_record

        if (
            any(type(n) is not int or n < 0 for n in (ident, generation))
            or ident in identifiers
        ):
            raise SaveFormatError(
                "ProtoCell IDs and generations must be "
                "nonnegative integers with unique IDs"
            )

        if any(
            type(value) not in (int, float)
            or not -1e300 <= value <= 1e300
            or not isfinite(value)
            for value in values
        ):
            raise SaveFormatError(
                "ProtoCell attributes must be finite numbers"
            )

        if not space.contains(*values[:2]):
            raise SaveFormatError(
                "ProtoCell lies outside the physical world"
            )

        identifiers.add(ident)

        cell = ProtoCell(ident, generation, *map(float, values), genome=genome, activity=activity)
        if activity.death and cell.is_alive:
            raise SaveFormatError("Living cell has a death record")
        # Pre-phenotype v2 founders used fixed reserves for every genome.
        if version == 2 and (cell.age, cell.energy, cell.hydration, cell.nutrients, cell.waste,
                             cell.diameter, cell.biomass) == (0, 50, 80, 10, 0, 1, 1) and genome != G0:
            p = cell.phenotype
            cell.diameter, cell.biomass = p.natural_diameter, p.natural_biomass
            cell.energy, cell.hydration = .5 * p.energy_capacity, .8 * p.water_capacity
            cell.nutrients = .5 * p.nutrient_capacity
        try:
            # Legacy corpses may have negative health. Preserve that exact historical value.
            calculate_physiology(cell if cell.health >= 0 else replace(cell, health=0))
        except ValueError as error:
            raise SaveFormatError(f"Invalid reserves for cell {ident}") from error
        population.append(cell)

    return population


def encode_generators(generators: dict[str, np.random.Generator]) -> dict:
    states = {}
    for name, generator in generators.items():
        if not isinstance(name, str) or not name or not isinstance(generator, np.random.Generator):
            raise SaveFormatError("Generators must map nonempty names to NumPy Generator objects")
        kind = type(generator.bit_generator).__name__
        if kind not in RNG_TYPES:
            raise SaveFormatError(f"Unsupported random generator: {kind}")
        states[name] = generator.bit_generator.state
    return states


def decode_generators(states: dict) -> dict[str, np.random.Generator]:
    if not isinstance(states, dict):
        raise SaveFormatError("Invalid generator state table")
    generators = {}
    for name, state in states.items():
        try:
            if not isinstance(name, str) or not name or not isinstance(state, dict):
                raise ValueError("Invalid generator record")
            generator_type = RNG_TYPES[state["bit_generator"]]
            _validate_generator(state)
            generator = generator_type(0)
            generator.state = state
            generators[name] = np.random.Generator(generator)
        except (KeyError, ValueError, TypeError, IndexError, OverflowError) as error:
            raise SaveFormatError(f"Invalid random generator state for {name!r}") from error
    return generators


def _validate_generator(record: dict) -> None:
    def integer(value, limit):
        if type(value) is not int or not 0 <= value <= limit:
            raise ValueError("Random state integer out of range")

    def vector(value, length, bits):
        if not isinstance(value, list) or len(value) != length:
            raise ValueError("Random state vector has the wrong length")
        for element in value:
            integer(element, 2**bits - 1)

    kind, state = record["bit_generator"], record["state"]
    if not isinstance(state, dict):
        raise ValueError("Random state must be an object")
    if kind == "MT19937":
        vector(state["key"], 624, 32)
        integer(state["pos"], 624)
        return
    integer(record["has_uint32"], 1)
    integer(record["uinteger"], 2**32 - 1)
    if kind in ("PCG64", "PCG64DXSM"):
        integer(state["state"], 2**128 - 1)
        integer(state["inc"], 2**128 - 1)
    elif kind == "Philox":
        vector(state["counter"], 4, 64)
        vector(state["key"], 2, 64)
        vector(record["buffer"], 4, 64)
        integer(record["buffer_pos"], 4)
    else:
        vector(state["state"], 4, 64)


def validate_clock(clock: dict) -> None:
    if not isinstance(clock, dict) or set(clock) != {"tick", "paused", "speed", "credit"}:
        raise SaveFormatError("Invalid simulation clock fields")
    tick, paused = clock["tick"], clock["paused"]
    speed, credit = clock["speed"], clock["credit"]
    if (type(tick) is not int or not 0 <= tick < 2**53 or type(paused) is not bool
            or type(speed) not in (int, float) or not 0.25 <= speed <= 8
            or type(credit) not in (int, float) or not 0 <= credit < 1):
        raise SaveFormatError("Simulation clock contains out-of-range values")


def state_arrays(environment: Environment) -> dict[str, np.ndarray]:
    return {"waste": environment.waste, "overflow": environment.overflow,
            "nutrients": environment.resources.nutrients, "moisture": environment.resources.moisture,
            "productivity": environment.resources.productivity, "lake_volume": environment.lakes.volume,
            "lake_overflow": environment.lakes.overflow, "moisture_lake_mask": environment.moisture_lake_mask}


def array_shapes(world: World) -> dict:
    grid = world.terrain.elevation.shape
    basins = world.lakes.capacity.shape
    return {"waste": grid, "overflow": grid,
            "nutrients": grid, "moisture": grid, "productivity": grid, "lake_volume": basins,
            "lake_overflow": basins, "moisture_lake_mask": world.lakes.footprint.shape}


def validate_arrays(arrays: dict[str, np.ndarray], environment: Environment) -> None:
    expected = array_shapes(environment.world)
    for name, array in arrays.items():
        if array.dtype.newbyteorder("<") != ARRAY_TYPES[name] or array.shape != expected[name]:
            raise SaveFormatError(f"Invalid shape or dtype for {name}")
        if not np.isfinite(array).all() or (array < 0).any():
            raise SaveFormatError(f"Invalid numerical values for {name}")
    for name, limit in (("nutrients", environment.world.soil.capacity), ("moisture", 1),
                        ("productivity", 1), ("lake_volume", environment.world.lakes.capacity)):
        if (arrays[name] > limit).any():
            raise SaveFormatError(f"Values above model capacity in {name}")
