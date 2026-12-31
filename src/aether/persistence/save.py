"""Write a validated snapshot to a sibling temporary file and atomically replace it."""

from collections.abc import Iterable, Mapping
import json
import os
from dataclasses import replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from aether.environment.simulation import Environment
from aether.organisms.cell import ProtoCell

from .schema import (ARRAY_TYPES, MANIFEST, MAX_METADATA_BYTES, VERSION, SaveFormatError, encode_generators,
                     population_records, state_arrays, validate_arrays, validate_biology, validate_clock, world_fingerprint)


def _numpy_json(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def save_simulation(path: str | Path, environment: Environment, population: Iterable[ProtoCell] | None = None, *,
                    generators: Mapping[str, np.random.Generator] | None = None) -> None:
    """Save a simulation between ticks. An existing target survives a failed write."""
    clock = {"tick": environment.tick, "paused": environment.paused,
             "speed": environment.speed, "credit": environment._credit}
    validate_clock(clock)
    if population is None:
        population = environment.population
    attached = population is environment.population
    if not attached and environment.population:
        if list(population) != environment.population:
            raise SaveFormatError("Cannot replace a running population during save")
        population = environment.population
        attached = True
    validate_biology(environment.biological_hours, attached)
    arrays = state_arrays(environment)
    validate_arrays(arrays, environment)
    if replace(environment.world.config, clock=environment.config.clock) != environment.config:
        raise SaveFormatError("Environment configuration differs from its generated world")
    metadata = {"format_version": VERSION, "configuration": environment.config.to_mapping(),
                "world_fingerprint": world_fingerprint(environment.world), "clock": clock,
                "biological_hours": environment.biological_hours, "attached": attached,
                "population": population_records(population, environment.world.space),
                "generators": encode_generators(dict(generators or {}))}
    encoded = json.dumps(metadata, allow_nan=False, default=_numpy_json, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_METADATA_BYTES:
        raise SaveFormatError("Snapshot metadata is too large")

    target = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr(MANIFEST, encoded)
                for name, array in arrays.items():
                    with archive.open(f"{name}.npy", "w") as entry:
                        np.save(entry, np.asarray(array, dtype=ARRAY_TYPES[name]), allow_pickle=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
