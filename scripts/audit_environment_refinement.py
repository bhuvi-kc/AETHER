"""Reproduce freshwater and fixed-extent resolution comparisons."""

from argparse import ArgumentParser
from dataclasses import replace
from math import sqrt
from time import perf_counter

import numpy as np

from aether.environment.presets import PRESETS, load_preset
from aether.environment.simulation import Environment
from aether.environment.world import generate_world


def report_presets(seeds):
    print("preset,seed,lake_pct,river_pct,freshwater_pct")
    for name in PRESETS:
        base = load_preset(name)
        for seed in dict.fromkeys((base.seed, *seeds)):
            world = generate_world(replace(base, seed=seed))
            water = world.hydrology
            lake = water.lake_id > 0
            print(f"{name},{seed},{100 * lake.mean():.3f},{100 * water.river.mean():.3f},"
                  f"{100 * (lake | water.river).mean():.3f}")


def report_resolution(sizes, ticks):
    print("grid,capacity,initial_nutrients,channel_length_index,generation_seconds,ms_per_tick")
    for size in sizes:
        config = replace(load_preset("temperate"), width=size, height=size)
        start = perf_counter()
        world = generate_world(config)
        simulation = Environment(world, config)
        setup = perf_counter() - start
        capacity = world.soil.capacity.sum(dtype=np.float64)
        stock = simulation.resources.nutrients.sum(dtype=np.float64)
        index = world.hydrology.river.sum() / sqrt(world.hydrology.river.size)
        start = perf_counter()
        for _ in range(ticks):
            simulation.step()
        elapsed = (perf_counter() - start) * 1000 / ticks
        print(f"{size},{capacity:.2f},{stock:.2f},{index:.3f},{setup:.3f},{elapsed:.2f}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=[17, 42, 73])
    parser.add_argument("--sizes", type=int, nargs="+", default=[128, 256, 512, 1024])
    parser.add_argument("--ticks", type=int, default=12)
    args = parser.parse_args()
    if args.ticks < 1:
        parser.error("--ticks must be positive")
    report_presets(args.seeds)
    report_resolution(args.sizes, args.ticks)
