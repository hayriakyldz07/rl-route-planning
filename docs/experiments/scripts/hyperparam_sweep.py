"""Hyperparameter sweep used by docs/experiments/2026-12-17-ilk-hiperparametre-ayari.md.

    python docs/experiments/scripts/hyperparam_sweep.py

For each (map, episodes, decay_fraction) it trains with 20 seeds using the same
code path as routeplan.train (env + agent + run_episode), but without writing run
directories, and reports how many seeds end with an optimal greedy path.
"""

from __future__ import annotations

import time
from pathlib import Path

from routeplan.agent import EpsilonSchedule, QLearningAgent, run_episode
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.maps import load_map

ROOT = Path(__file__).resolve().parents[3]
SEEDS = range(20)
GRID = {
    "2x2": {"episodes": [2, 5, 10, 25, 300], "decay_fraction": [0.7]},
    "4x4": {"episodes": [10, 25, 50, 100, 2000], "decay_fraction": [0.5, 0.7, 0.9]},
    "8x8": {"episodes": [50, 100, 250, 500, 1000, 10000], "decay_fraction": [0.5, 0.7, 0.9]},
}


def train_once(grid_map, episodes: int, decay_fraction: float, seed: int) -> tuple[bool, int]:
    env = GridWorldEnv(grid_map)  # default rewards / max_steps_factor, as in the configs
    agent = QLearningAgent(env.observation_space.n, env.action_space.n, 0.1, 0.99, seed=seed)
    schedule = EpsilonSchedule(1.0, 0.05, decay_fraction, episodes)
    for ep in range(episodes):
        run_episode(env, agent, schedule(ep))
    path = agent.greedy_path(env)
    reached = path[-1] == grid_map.goal
    return reached and len(path) - 1 == shortest_path_length(grid_map), len(path) - 1


def main() -> None:
    print(f"| map | episodes | decay_fraction | optimal / {len(SEEDS)} | failed seeds (greedy len) | s/run |")
    print("|---|---|---|---|---|---|")
    for name, grid in GRID.items():
        grid_map = load_map(ROOT / "maps" / f"{name}.txt")
        for df in grid["decay_fraction"]:
            for episodes in grid["episodes"]:
                t0 = time.perf_counter()
                results = [train_once(grid_map, episodes, df, s) for s in SEEDS]
                per_run = (time.perf_counter() - t0) / len(SEEDS)
                ok = sum(r[0] for r in results)
                failed = ", ".join(f"{s} ({r[1]})" for s, r in zip(SEEDS, results) if not r[0])
                print(f"| {name} | {episodes} | {df} | {ok} | {failed or '-'} | {per_run:.2f} |",
                      flush=True)


if __name__ == "__main__":
    main()
