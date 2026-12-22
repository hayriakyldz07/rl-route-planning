"""Scaling experiment (Phase 2, step 5): maze size x loop_ratio x q_init.

    python docs/experiments/scripts/scaling_sweep.py                        # full sweep
    python docs/experiments/scripts/scaling_sweep.py --csv out.csv          # also save every run
    python docs/experiments/scripts/scaling_sweep.py --sizes 15 --loop-ratios 0.05 \
        --q-inits 0 --episodes 15=400                                       # validate one value

Every combination is trained on 5 mazes (maze seeds 1-5) x 4 agent seeds (0-3) = 20 runs.
Mazes are generated in memory (nothing is written to maps/). Each run uses the same code
path as routeplan.train (env + agent + run_episode, default rewards and max_steps_factor)
but writes no run directory.

During training the greedy policy is checked every `check_every` episodes and after the
last one. Greedy rollouts use their own RNG, default_rng([seed, 1]) as in train.py, so
checking does not change the training. Recorded per run:
  first_goal        first training episode that reached G (exploration cost)
  first_optimal     first check where greedy == BFS
  stable_optimal    first check after which every later check (and the end) is optimal
  final_optimal     greedy == BFS after the last episode (the v1 success criterion)
  env_steps, duration_s
Episode numbers count trained episodes: "stable 250" means optimal from episode 250 on.

Caveat: the epsilon schedule depends on the total episode count, so "optimal at episode X"
in a long run does not mean "X episodes are enough". A chosen value must be validated
with its own run (the last command above).
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from dataclasses import fields as fields_of

import numpy as np

from routeplan.agent import EpsilonSchedule, QLearningAgent, run_episode
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.maps import parse_map
from routeplan.mazegen import generate_maze

MAZE_SEEDS = range(1, 6)
AGENT_SEEDS = range(4)
DEFAULT_EPISODES = {15: 3000, 31: 10000}  # the first-guess config values
DEFAULT_CHECK_EVERY = {15: 10, 31: 25}
EPSILON = {"start": 1.0, "end": 0.05, "decay_fraction": 0.7}


@dataclass(frozen=True)
class Job:
    size: int
    loop_ratio: float
    q_init: float
    maze_seed: int
    agent_seed: int
    episodes: int
    check_every: int


@dataclass
class RunResult:
    size: int
    loop_ratio: float
    q_init: float
    maze_seed: int
    agent_seed: int
    episodes: int
    bfs_length: int
    first_goal: int | None
    first_optimal: int | None
    stable_optimal: int | None
    final_optimal: bool
    final_greedy_length: int
    env_steps: int
    duration_s: float


def train_once(job: Job) -> RunResult:
    lines = generate_maze(job.size, job.maze_seed, job.loop_ratio)
    grid_map = parse_map("\n".join(lines), name=f"maze-{job.size}-s{job.maze_seed}")
    bfs_length = shortest_path_length(grid_map)
    env = GridWorldEnv(grid_map)
    agent = QLearningAgent(env.observation_space.n, env.action_space.n, 0.1, 0.99,
                           seed=job.agent_seed, q_init=job.q_init)
    eval_rng = np.random.default_rng([job.agent_seed, 1])
    schedule = EpsilonSchedule(n_episodes=job.episodes, **EPSILON)

    def greedy_optimal() -> tuple[bool, int]:
        path = agent.greedy_path(env, rng=eval_rng)
        length = len(path) - 1
        return path[-1] == grid_map.goal and length == bfs_length, length

    started = time.perf_counter()
    first_goal = first_optimal = stable_optimal = None
    env_steps = 0
    optimal, length = False, 0
    for ep in range(job.episodes):
        result = run_episode(env, agent, schedule(ep))
        env_steps += result.steps
        if first_goal is None and result.success:
            first_goal = ep + 1
        trained = ep + 1
        if trained % job.check_every == 0 or trained == job.episodes:
            optimal, length = greedy_optimal()
            if optimal:
                if first_optimal is None:
                    first_optimal = trained
                if stable_optimal is None:
                    stable_optimal = trained
            else:
                stable_optimal = None  # broke again: stability must restart later
    return RunResult(
        job.size, job.loop_ratio, job.q_init, job.maze_seed, job.agent_seed, job.episodes,
        bfs_length, first_goal, first_optimal, stable_optimal, optimal, length,
        env_steps, round(time.perf_counter() - started, 3),
    )


# --- reporting -------------------------------------------------------------------------------


def _median_max(values: list[int | None]) -> str:
    """'median / max' over runs; runs where the event never happened are counted apart."""
    known = [v for v in values if v is not None]
    missing = len(values) - len(known)
    if not known:
        return f"– ({missing} yok)"
    text = f"{statistics.median(known):g} / {max(known)}"
    return text + (f" ({missing} yok)" if missing else "")


def summary_table(results: list[RunResult]) -> str:
    groups: dict[tuple, list[RunResult]] = {}
    for r in results:
        groups.setdefault((r.size, r.loop_ratio, r.q_init, r.episodes), []).append(r)
    out = [
        "| boyut | loop | q_init | episode | BFS ort. | son optimal | ilk hedef (med / maks) "
        "| ilk optimal (med / maks) | kalıcı optimal (med / maks) | adım/run (ort.) | sn/run |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for (size, loop, q_init, episodes), rs in sorted(groups.items()):
        out.append(
            f"| {size}x{size} | {loop:g} | {q_init:g} | {episodes} "
            f"| {statistics.mean(r.bfs_length for r in rs):.0f} "
            f"| {sum(r.final_optimal for r in rs)}/{len(rs)} "
            f"| {_median_max([r.first_goal for r in rs])} "
            f"| {_median_max([r.first_optimal for r in rs])} "
            f"| {_median_max([r.stable_optimal for r in rs])} "
            f"| {statistics.mean(r.env_steps for r in rs) / 1e6:.2f} M "
            f"| {statistics.mean(r.duration_s for r in rs):.1f} |"
        )
    return "\n".join(out)


def failures(results: list[RunResult]) -> str:
    bad = [r for r in results if not r.final_optimal]
    if not bad:
        return "Bütün run'lar sonda optimal."
    lines = ["Sonda optimal olmayan run'lar (boyut, loop, q_init, maze seed, ajan seed: greedy / BFS):"]
    for r in sorted(bad, key=lambda r: (r.size, r.loop_ratio, r.q_init, r.maze_seed, r.agent_seed)):
        lines.append(f"  {r.size}, {r.loop_ratio:g}, {r.q_init:g}, s{r.maze_seed}, a{r.agent_seed}: "
                     f"{r.final_greedy_length} / {r.bfs_length}")
    return "\n".join(lines)


# --- CLI -------------------------------------------------------------------------------------


def _size_map(items: list[str] | None, default: dict[int, int], flag: str) -> dict[int, int]:
    out = dict(default)
    for item in items or []:
        size, _, value = item.partition("=")
        if not value:
            raise SystemExit(f"{flag}: expected SIZE=N, got {item!r}")
        out[int(size)] = int(value)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sizes", type=int, nargs="+", default=[15, 31])
    parser.add_argument("--loop-ratios", type=float, nargs="+", default=[0.0, 0.05, 0.25])
    parser.add_argument("--q-inits", type=float, nargs="+", default=[0.0, 1.0])
    parser.add_argument("--episodes", nargs="+", metavar="SIZE=N",
                        help="episodes per size (default 15=3000 31=10000)")
    parser.add_argument("--check-every", nargs="+", metavar="SIZE=K",
                        help="greedy check interval per size (default 15=10 31=25)")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--csv", help="also write one row per run to this file")
    args = parser.parse_args(argv)

    episodes = _size_map(args.episodes, DEFAULT_EPISODES, "--episodes")
    check_every = _size_map(args.check_every, DEFAULT_CHECK_EVERY, "--check-every")
    for size in args.sizes:
        if size not in episodes or size not in check_every:
            raise SystemExit(f"no episode count / check interval for size {size}")

    # Largest runs first so the pool is not left waiting on one long job at the end.
    jobs = [
        Job(size, loop, q_init, ms, seed, episodes[size], check_every[size])
        for size in sorted(args.sizes, reverse=True)
        for loop in args.loop_ratios
        for q_init in args.q_inits
        for ms in MAZE_SEEDS
        for seed in AGENT_SEEDS
    ]
    print(f"{len(jobs)} run, {args.workers} işçi süreç", flush=True)
    started = time.perf_counter()
    results: list[RunResult] = []
    fields = [f.name for f in fields_of(RunResult)]
    # With --csv every finished run is appended at once, so an interrupted sweep keeps
    # what it has done; the file is rewritten sorted at the end.
    csv_file = open(args.csv, "w", encoding="utf-8", newline="") if args.csv else None
    try:
        writer = csv.DictWriter(csv_file, fieldnames=fields) if csv_file else None
        if writer:
            writer.writeheader()
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(train_once, job) for job in jobs]
            for i, future in enumerate(as_completed(futures), 1):
                result = future.result()
                results.append(result)
                if writer:
                    writer.writerow(asdict(result))
                    csv_file.flush()
                if i % 20 == 0 or i == len(jobs):
                    print(f"  {i}/{len(jobs)} bitti ({time.perf_counter() - started:.0f} sn)",
                          flush=True)
    finally:
        if csv_file:
            csv_file.close()

    print()
    print(summary_table(results))
    print()
    print(failures(results))
    print(f"\nToplam süre: {time.perf_counter() - started:.0f} sn")

    if args.csv:
        rows = sorted((asdict(r) for r in results),
                      key=lambda d: (d["size"], d["loop_ratio"], d["q_init"],
                                     d["maze_seed"], d["agent_seed"]))
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        print(f"CSV: {args.csv}")


if __name__ == "__main__":
    main()
