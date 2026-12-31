from io import BytesIO
import json
from zipfile import ZipFile

import numpy as np
import pytest

from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.organisms.genome import G0
from aether.organisms.settings import BiologyConfig
from aether.persistence import SaveFormatError, load_simulation, save_simulation
from aether.persistence.schema import MANIFEST, state_arrays


def sample():
    cfg = WorldConfig(width=36, height=25, biology=BiologyConfig(initial_population=23, max_step_hours=.5))
    return Environment.founded(cfg)


def test_running_exact_continuation(tmp_path):
    a = sample()
    a.paused = False
    a.advance(.7)
    for _ in range(31):
        a.step()
    assert a.waste.sum() > 0 and any(c.activity.active for c in a.population)
    a.overflow[2, 3] = 6
    a.population[0].health = 0
    a.population[0].activity.death = "thermal"
    path = tmp_path / "snapshot"
    save_simulation(path, a)
    snap = load_simulation(path)
    b = snap.environment
    assert b.population is snap.population and b.population == a.population
    assert b.config == a.config
    for _ in range(25):
        assert a.advance(.47) == b.advance(.47)
        assert a.population == b.population and a.biological_hours == b.biological_hours
        assert a.ledger == b.ledger
    for name, data in state_arrays(a).items():
        np.testing.assert_array_equal(state_arrays(b)[name], data)


def rewrite(path, change):
    with ZipFile(path) as source:
        files = {name: source.read(name) for name in source.namelist()}
    metadata = json.loads(files[MANIFEST])
    change(metadata, files)
    files[MANIFEST] = json.dumps(metadata).encode()
    with ZipFile(path, "w") as target:
        for name, data in files.items():
            target.writestr(name, data)


@pytest.mark.parametrize("version", [1, 2])
def test_old_archives_have_explicit_initial_state(tmp_path, version):
    env = sample()
    path = tmp_path / "old"
    save_simulation(path, env)

    def legacy(meta, files):
        meta["format_version"] = version
        for key in ("attached", "biological_hours"):
            del meta[key]
        for key in ("biology", "metabolism", "genetics", "excretion", "movement", "physiology"):
            del meta["configuration"][key]
        for record in meta["population"]:
            del record[-1]
            if version == 1:
                del record[-1]
            record[5:10] = [1, 50, 80, 10, 1]
        for key in ("waste.npy", "overflow.npy"):
            del files[key]
        buffer = BytesIO()
        np.save(buffer, env.resources.nutrients.astype("<f4"))
        files["nutrients.npy"] = buffer.getvalue()
    rewrite(path, legacy)
    sim = load_simulation(path).environment
    assert not sim.waste.any() and not sim.overflow.any() and sim.biological_hours == 0
    for old, new in zip(env.population, sim.population):
        assert new.genome == (old.genome if version == 2 else G0)
        assert new.position == old.position and new.energy == pytest.approx(new.phenotype.energy_capacity / 2)
    sim.step()
    assert sim.population[0].age == 1


@pytest.mark.parametrize("damage", ["waste", "event", "clock", "negative", "genome"])
def test_invalid_biology_rejected(tmp_path, damage):
    env = sample()
    path = tmp_path / "bad"
    save_simulation(path, env)

    def corrupt(meta, files):
        cell = meta["population"][0]
        if damage == "waste":
            buffer = BytesIO()
            np.save(buffer, np.full(env.waste.shape, -1.0))
            files["waste.npy"] = buffer.getvalue()
        elif damage == "clock":
            meta["biological_hours"] = -1
        elif damage == "negative":
            cell[6] = -1
        elif damage == "genome":
            del cell[-2]["size"]
        else:
            cell[-1]["event"] = 2.4

    rewrite(path, corrupt)
    with pytest.raises(SaveFormatError):
        load_simulation(path)
