"""Read a versioned snapshot without extracting files or unpickling objects."""

import json
from math import prod
from pathlib import Path
from struct import error as StructError
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

import numpy as np

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.environment.world import generate_world

from .schema import (ARRAY_TYPES, MANIFEST, MAX_METADATA_BYTES, VERSION, SaveFormatError, SimulationSnapshot,
                     array_shapes, decode_generators, population_from_records, validate_arrays, validate_clock,
                     LEGACY_TYPES, validate_biology, world_fingerprint)


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise SaveFormatError("Snapshot metadata contains duplicate keys")
    return result


def _invalid_constant(value):
    raise SaveFormatError(f"Invalid JSON constant {value}")


def _read_manifest(archive: ZipFile) -> dict:
    names = archive.namelist()
    if names.count(MANIFEST) != 1:
        raise SaveFormatError("Unexpected, missing or duplicate archive entries")
    if archive.getinfo(MANIFEST).file_size > MAX_METADATA_BYTES:
        raise SaveFormatError("Snapshot metadata is too large")
    with archive.open(MANIFEST) as entry:
        metadata = json.loads(entry.read(MAX_METADATA_BYTES + 1), object_pairs_hook=_unique_keys,
                              parse_constant=_invalid_constant)
    if not isinstance(metadata, dict) or type(metadata.get("format_version")) is not int:
        raise SaveFormatError("Missing or invalid snapshot format version")
    if metadata["format_version"] not in (1, 2, VERSION):
        raise SaveFormatError(f"Unsupported snapshot format version {metadata['format_version']}")
    keys = {"format_version", "configuration", "world_fingerprint", "clock", "population", "generators"}
    types = LEGACY_TYPES
    if metadata["format_version"] == VERSION:
        keys.update(("attached", "biological_hours"))
        types = ARRAY_TYPES
    expected = {MANIFEST, *(f"{name}.npy" for name in types)}
    if len(names) != len(expected) or set(names) != expected:
        raise SaveFormatError("Unexpected, missing or duplicate archive entries")
    if set(metadata) != keys:
        raise SaveFormatError("Invalid snapshot metadata fields")
    return metadata


def _read_array(archive: ZipFile, name: str, shape: tuple[int, ...], dtype: np.dtype) -> np.ndarray:
    size = prod(shape) * dtype.itemsize
    filename = f"{name}.npy"
    if not size <= archive.getinfo(filename).file_size <= size + 4096:
        raise SaveFormatError(f"Invalid file size for {name}")
    with archive.open(filename) as entry:
        version = np.lib.format.read_magic(entry)
        if version != (1, 0):
            raise SaveFormatError(f"Unsupported NumPy header version for {name}")
        declared_shape, ordered, declared_dtype = np.lib.format.read_array_header_1_0(entry, max_header_size=4096)
        if declared_shape != shape or declared_dtype != dtype or ordered:
            raise SaveFormatError(f"Invalid NumPy shape, dtype or array order for {name}")
        data = entry.read(size + 1)
    if len(data) != size:
        raise SaveFormatError(f"Invalid array payload length for {name}")
    return np.frombuffer(data, dtype=dtype).reshape(shape).astype(dtype.newbyteorder("="), copy=True)


def load_simulation(path: str | Path) -> SimulationSnapshot:
    """Load and validate a snapshot, then restore a simulation ready to step."""
    source = Path(path)
    if source.stat().st_size > 64 * 1024**2:
        raise SaveFormatError("Snapshot archive exceeds 64 MiB")
    try:
        with ZipFile(source) as archive:
            metadata = _read_manifest(archive)
            config = WorldConfig.from_mapping(metadata["configuration"])
            clock = metadata["clock"]
            validate_clock(clock)
            population = population_from_records(
                metadata["population"],
                config.space,
                version=metadata["format_version"]
            )
            generators = decode_generators(metadata["generators"])
            world = generate_world(config)
            if metadata["world_fingerprint"] != world_fingerprint(world):
                raise SaveFormatError("Snapshot terrain or environment differs from the regenerated world")
            legacy = metadata["format_version"] < VERSION
            types = LEGACY_TYPES if legacy else ARRAY_TYPES
            shapes = array_shapes(world)
            arrays = {name: _read_array(archive, name, shapes[name], dtype) for name, dtype in types.items()}
            if legacy:
                arrays["nutrients"] = arrays["nutrients"].astype(np.float64)
                arrays["waste"] = np.zeros(shapes["waste"])
                arrays["overflow"] = np.zeros(shapes["overflow"])
            hours = metadata.get("biological_hours", 0.0)
            attached = metadata.get("attached", True)
            validate_biology(hours, attached)
    except SaveFormatError:
        raise
    except (BadZipFile, EOFError, ValueError, TypeError, OverflowError, RuntimeError, StructError, CompressionError) as error:
        raise SaveFormatError(f"Invalid simulation snapshot: {error}") from error

    environment = Environment(world, config, population if attached else None)
    environment.biological_hours = hours
    environment.waste = arrays["waste"]
    environment.overflow = arrays["overflow"]
    validate_arrays(arrays, environment)
    environment.resources.nutrients = arrays["nutrients"]
    environment.resources.moisture = arrays["moisture"]
    environment.resources.productivity = arrays["productivity"]
    environment.lakes.volume = arrays["lake_volume"]
    environment.lakes.overflow = arrays["lake_overflow"]
    environment.moisture_lake_mask = arrays["moisture_lake_mask"]
    environment.tick = clock["tick"]
    environment.paused = clock["paused"]
    environment.speed = clock["speed"]
    environment._credit = clock["credit"]
    environment.weather = environment.drivers.at(config.climate, config.clock, environment.days)
    environment._lake_depths = world.lakes.depths(environment.lakes)
    environment._visible_depths = environment._lake_depths.copy()
    environment.lake_id, environment.lake_depth = world.lakes.maps(environment._lake_depths)
    environment.refresh_freshwater()
    return SimulationSnapshot(environment, population, generators)
