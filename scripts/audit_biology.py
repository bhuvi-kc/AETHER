"""Headless calibration and independent balance checks. Outputs one JSON object per run."""
import argparse
from collections import Counter
from dataclasses import asdict, replace
import json
from statistics import median
from time import perf_counter

import numpy as np

from aether.environment.config import WorldConfig
from aether.environment.presets import PRESETS, load_preset
from aether.environment.simulation import Environment
from aether.organisms.accounting import Inventory, Ledger
from aether.organisms.biology import advance_biology
from aether.organisms.physiology import calculate_physiology


def summary(env):
    live = [c for c in env.population if c.is_alive]
    snapshots = [calculate_physiology(c) for c in live]
    result = {"living": len(live), "soil": float(env.resources.nutrients.sum()),
              "external_waste": float(env.waste.sum())}
    for field in ("energy_saturation", "hydration_saturation", "nutrient_saturation", "waste_saturation"):
        values = [getattr(s, field) for s in snapshots]
        result[field] = np.percentile(values, [10, 50, 90]).tolist() if values else []
    return result


def audit(cfg, ticks):
    env = Environment.founded(cfg)
    history = {0: summary(env)}
    total, errors = Ledger(), Counter()
    moved = set()
    maximum_speed = 0.0
    stranded = 0
    for tick in range(1, ticks + 1):
        env.step_environment()
        before = Inventory.sample(env)
        flux = advance_biology(env)
        total.add(flux)
        for key, residual in Inventory.sample(env).residuals(before, flux).items():
            if not np.isfinite(residual) or abs(residual) > 1e-6:
                raise ArithmeticError((tick, key, residual))
            errors[key] = max(errors[key], abs(residual))
        for cell in env.population:
            if cell.activity.speed:
                tile = cfg.space.grid_index(*cell.position, env.waste.shape)
                if not env.terrestrial(tile):
                    raise ArithmeticError((tick, cell.cell_id, "move into water"))
                moved.add(cell.cell_id)
                maximum_speed = max(maximum_speed, cell.activity.speed)
            elif cell.is_alive and cell.activity.blocked:
                stranded += 1
        if tick in (ticks // 4, ticks // 2, ticks):
            history[tick] = summary(env)
    return dict(history=history, flux=asdict(total), max_residuals=dict(errors),
                ever_moved=len(moved), peak_speed=maximum_speed, stationary_blocked_samples=stranded,
                deaths=dict(Counter(c.activity.death for c in env.population if not c.is_alive)))


def benchmark(count, ticks):
    import os
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    import pygame
    from aether.visualization.viewer import Viewer

    pygame.init()
    base = WorldConfig()
    cfg = replace(base, biology=replace(base.biology, initial_population=count))
    viewer = Viewer(pygame.display.set_mode((1366, 768)), cfg)
    env = viewer.environment
    samples = []
    for _ in range(ticks + 1):
        start = perf_counter()
        env.step_environment()
        middle = perf_counter()
        env.ledger = advance_biology(env)
        end = perf_counter()
        viewer.draw()
        samples.append((middle - start, end - middle, end - start, perf_counter() - end))
    times = [round(1000 * median(series), 3) for series in zip(*samples[1:])]
    return dict(population=len(env.population), median_ms=dict(zip(("environment", "biology", "tick", "draw"), times)),
                transfer_arrays_bytes=env.overflow.nbytes + env.waste.nbytes + env.resources.nutrients.nbytes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticks", type=int, default=192)
    parser.add_argument("--seeds", type=int, nargs="+", default=[17, 42])
    parser.add_argument("--worlds", nargs="+", choices=["default", *PRESETS], default=["default", *PRESETS])
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    if args.ticks <= 0:
        parser.error("ticks must be positive")
    if args.benchmark:
        for count in (100, 500, 1000, 5000):
            print(json.dumps(benchmark(count, args.ticks)), flush=True)
    else:
        for name in args.worlds:
            base = WorldConfig() if name == "default" else load_preset(name)
            for seed in args.seeds:
                result = audit(replace(base, seed=seed), args.ticks)
                print(json.dumps(dict(world=name, seed=seed, **result)), flush=True)
