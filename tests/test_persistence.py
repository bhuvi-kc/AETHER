from dataclasses import replace
from io import BytesIO
import json
from zipfile import ZipFile

import numpy as np
import pytest

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.environment.space import Space
from aether.environment.world import generate_world
from aether.organisms.population import generate_population
from aether.persistence import SaveFormatError, load_simulation, save_simulation
from aether.persistence.schema import MANIFEST, RNG_TYPES, state_arrays


@pytest.fixture
def sample():
    cfg = WorldConfig(width=100, height=72, space=Space(180, 103))
    base = generate_world(cfg)
    sim = Environment(base, cfg)
    population = generate_population(base.soil.ground, base.space, cfg.seed, 19)
    return sim, population


def test_roundtrip_restores_and_continues_from_the_same_state(tmp_path, sample):
    sim, population = sample
    population[0].energy = 27.75
    population[0].age = 6.25
    population[0].health = -1
    rngs = {name: np.random.Generator(cls(55)) for name, cls in RNG_TYPES.items()}
    for rng in rngs.values():
        rng.integers(0, 5, size=15, dtype=np.uint32)
    sim.speed = 2.0
    sim.paused = False
    sim.advance(0.9)
    assert sim.tick == 3 and sim._credit > 0
    sim.step()
    target = tmp_path / "sample.aether"
    save_simulation(target, sim, population, generators=rngs)
    snapshot = load_simulation(target)
    restored = snapshot.environment
    assert restored.config == sim.config and restored.world.space == sim.world.space
    assert restored.tick == sim.tick and restored.paused == sim.paused and restored.speed == sim.speed
    assert restored._credit == sim._credit
    assert snapshot.population == population
    np.testing.assert_array_equal(restored.lake_depth, sim.lake_depth)
    np.testing.assert_array_equal(restored.freshwater, sim.freshwater)
    for name, rng in rngs.items():
        np.testing.assert_array_equal(snapshot.generators[name].integers(0, 100, 64), rng.integers(0, 100, 64))

    for _ in range(16):
        assert restored.advance(0.17) == sim.advance(0.17)
    assert restored.tick == sim.tick
    for name, field in state_arrays(sim).items():
        actual = state_arrays(restored)[name]
        assert actual.dtype == field.dtype and actual.shape == field.shape
        np.testing.assert_array_equal(actual, field)


def test_roundtrip_empty_population_and_world_with_no_basins(tmp_path):
    cfg = WorldConfig(width=8, height=7, sea_level=1)
    simulation = Environment(generate_world(cfg), cfg)
    save_simulation(tmp_path / "water", simulation, [])
    result = load_simulation(tmp_path / "water")
    assert result.population == [] and result.generators == {}
    assert not result.environment.lakes.volume.size
    result.environment.step()
    assert result.environment.tick == 1
    assert not result.environment.resources.nutrients.any()


def test_failed_replace_preserves_previous_save(tmp_path, sample, monkeypatch):
    sim, population = sample
    target = tmp_path / "world.aether"
    save_simulation(target, sim, population)
    previous = target.read_bytes()

    def interruption(*args):
        raise OSError("simulated replacement failure")

    monkeypatch.setattr("aether.persistence.save.os.replace", interruption)
    sim.step()
    with pytest.raises(OSError, match="replacement failure"):
        save_simulation(target, sim, population)
    assert target.read_bytes() == previous
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("damage,expected", [("version", "Unsupported snapshot format version"),
                                            ("dimensions", "grid dimensions"), ("shape", "shape|file size"),
                                            ("range", "capacity"), ("fingerprint", "regenerated world"),
                                            ("generator", "random generator state")])
def test_loader_rejects_incompatible_or_malformed_states(tmp_path, sample, damage, expected):
    sim, population = sample
    source, broken = tmp_path / "source", tmp_path / "broken"
    save_simulation(source, sim, population)
    with ZipFile(source) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    metadata = json.loads(contents[MANIFEST])
    if damage == "version":
        metadata["format_version"] = 999
    elif damage == "dimensions":
        metadata["configuration"]["world"]["width"] = 10**9
    elif damage == "fingerprint":
        metadata["configuration"]["world"]["seed"] += 1
    elif damage == "generator":
        metadata["generators"]["bad"] = {"bit_generator": "MT19937", "state": {"key": [1], "pos": 0}}
    else:
        array = np.zeros((2, 2), dtype=np.float32) if damage == "shape" else np.full((72, 100), 2, dtype=np.float32)
        contents["moisture.npy"] = _npy(array)
    contents[MANIFEST] = json.dumps(metadata).encode()
    with ZipFile(broken, "w") as archive:
        for name, data in contents.items():
            archive.writestr(name, data)
    with pytest.raises(SaveFormatError, match=expected):
        load_simulation(broken)


def _npy(array):
    output = BytesIO()
    np.save(output, array, allow_pickle=False)
    return output.getvalue()


def test_rejects_truncated_archive_and_inconsistent_world_config(tmp_path, sample):
    sim, population = sample
    target = tmp_path / "bad"
    target.write_bytes(b"PK\x03\x04")
    with pytest.raises(SaveFormatError):
        load_simulation(target)
    wrong = Environment(sim.world, replace(sim.config, seed=32))
    with pytest.raises(SaveFormatError, match="configuration differs"):
        save_simulation(target, wrong, population)
