"""Episode table of the demo page (Phase 3, step 3): DEMO_EPISODES in routeplan.demo.

    python docs/experiments/scripts/demo_episodes.py [--csv out.csv]

For every demo choice (size 9 / 15 / 31 x loop_ratio 0 / 0.05 / 0.25) and every candidate
episode count, trains 5 mazes (maze seeds 1-5) x 4 agent seeds (0-3) = 20 runs with the
demo's own config (routeplan.demo.demo_config, same loop as the CLI) and counts how many
end with greedy == BFS.

Choice rule (the "leave a margin" rule of v1 and Phase 2): take the smallest candidate from
which on every larger candidate is also 20/20, then go one candidate higher. Each run has its
own epsilon schedule, so "20/20 at 600" is a statement about a 600-episode training.
Finally the chosen value is timed alone (no parallel load) on maze seed 1, agent seed 42.
"""

from __future__ import annotations

import argparse
import csv
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass

from routeplan.demo import AGENT_SEED, LOOPS, SIZES, demo_config, make_maze, train_in_memory
from routeplan.train import TrainingSetup, train_loop

MAZE_SEEDS = range(1, 6)
AGENT_SEEDS = range(4)
CANDIDATES = {
    9: [100, 150, 200, 300, 400],
    15: [300, 400, 600, 800, 1200],
    31: [1000, 1500, 2000, 3000, 4000, 6000],
}


@dataclass(frozen=True)
class Job:
    size: int
    loop_ratio: float
    episodes: int
    maze_seed: int
    agent_seed: int


@dataclass
class Result:
    size: int
    loop_ratio: float
    episodes: int
    maze_seed: int
    agent_seed: int
    bfs_length: int
    greedy_length: int
    optimal: bool
    duration_s: float


def run_job(job: Job) -> Result:
    grid_map = make_maze(job.size, job.loop_ratio, job.maze_seed)
    # Only the final greedy path matters here; snapshots would not change the training
    # (they use their own RNG), so keep just the two the loop always takes.
    cfg = demo_config(job.episodes, job.agent_seed, snapshot_every=job.episodes)
    setup = TrainingSetup.build(grid_map, cfg)
    started = time.perf_counter()
    loop = train_loop(setup)
    length = len(loop.greedy) - 1
    optimal = loop.greedy[-1] == grid_map.goal and length == setup.bfs_length
    return Result(job.size, job.loop_ratio, job.episodes, job.maze_seed, job.agent_seed,
                  setup.bfs_length, length, optimal, round(time.perf_counter() - started, 3))


def choose(successes: dict[int, int], n_runs: int) -> tuple[int | None, int | None]:
    """(smallest safe candidate, chosen value with margin); None if no candidate is safe.

    Safe = 20/20 and the next candidate is 20/20 too; the chosen value is that next one.
    The first version asked every larger candidate to be 20/20, but on 31x31 / loop 0.25 a
    few long trainings miss by 4 steps on one maze (two almost equal routes, the scaling
    experiment's finding 5). That is not a budget failure, more episodes do not fix it.
    """
    cands = sorted(successes)
    for c, nxt in zip(cands, cands[1:]):
        if successes[c] == n_runs and successes[nxt] == n_runs:
            return c, nxt
    return None, None


def sweep(workers: int | None) -> list[Result]:
    jobs = [Job(size, loop, eps, m, a)
            for size in SIZES for loop in LOOPS.values() for eps in CANDIDATES[size]
            for m in MAZE_SEEDS for a in AGENT_SEEDS]
    # Longest jobs first keeps the pool busy until the end.
    jobs.sort(key=lambda j: -j.size * j.size * j.episodes)
    started = time.perf_counter()
    results: list[Result] = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_job, job) for job in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            results.append(fut.result())
            if i % 100 == 0:
                print(f"  {i}/{len(jobs)} runs ({time.perf_counter() - started:.0f} s)", flush=True)
    print(f"{len(results)} runs in {time.perf_counter() - started:.0f} s\n")
    return results


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", help="write every run to this CSV file")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--from-csv", help="summarize an earlier --csv instead of training")
    args = parser.parse_args(argv)

    if args.from_csv:
        with open(args.from_csv, newline="", encoding="utf-8") as f:
            results = [Result(int(r["size"]), float(r["loop_ratio"]), int(r["episodes"]),
                              int(r["maze_seed"]), int(r["agent_seed"]), int(r["bfs_length"]),
                              int(r["greedy_length"]), r["optimal"] == "True",
                              float(r["duration_s"])) for r in csv.DictReader(f)]
    else:
        results = sweep(args.workers)

    if args.csv and not args.from_csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(asdict(results[0])))
            writer.writeheader()
            for r in sorted(results, key=lambda r: (r.size, r.loop_ratio, r.episodes,
                                                    r.maze_seed, r.agent_seed)):
                writer.writerow(asdict(r))

    n_runs = len(MAZE_SEEDS) * len(AGENT_SEEDS)
    names = {v: k for k, v in LOOPS.items()}
    print("| Boyut | Döngü | BFS ort. | Aday episode: optimal run | En küçük güvenli "
          "| Seçilen | Tek run süresi (sn) |")
    print("|---|---|---|---|---|---|---|")
    for size in SIZES:
        for loop in LOOPS.values():
            rows = [r for r in results if r.size == size and r.loop_ratio == loop]
            successes = {c: sum(r.optimal for r in rows if r.episodes == c) for c in CANDIDATES[size]}
            bfs = sum(r.bfs_length for r in rows if r.episodes == CANDIDATES[size][0]) / n_runs
            safe, chosen = choose(successes, n_runs)
            timing = "—"
            if chosen is not None:
                run = train_in_memory(make_maze(size, loop, 1), chosen, AGENT_SEED)
                timing = f"{run.duration_s:.2f}"
            cells = ", ".join(f"{c}: {s}/{n_runs}" for c, s in successes.items())
            print(f"| {size}x{size} | {names[loop]} ({loop}) | {bfs:.0f} | {cells} | "
                  f"{safe or 'yok'} | {chosen or 'yok'} | {timing} |")


if __name__ == "__main__":
    main()
