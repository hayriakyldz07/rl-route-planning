"""Algorithm comparison (Phase 3, step 5): random agent, Q-learning, SARSA and BFS.

    python docs/experiments/scripts/algo_compare.py [--csv out.csv] [--workers N]
    python docs/experiments/scripts/algo_compare.py --from-csv out.csv      # tables only

Settings (docs/specs/faz-3-sunum.md, decisions #17-18):
  maze-15  15x15 mazes, loop_ratio 0.05, maze seeds 1-5 x agent seeds 0-3, 800 episodes
  maze-31  31x31 mazes, loop_ratio 0.05, maze seeds 1-5 x agent seeds 0-3, 2000 episodes
  cliff    maps/cliff-4x12.txt with configs/cliff-*.yaml, agent seeds 0-19, 5000 episodes
Maze seed 1 is the map of configs/maze-15x15.yaml / maze-31x31.yaml; every other setting is
the configs' own (rewards, alpha, gamma, epsilon schedule).

Methods:
  q_learning, sarsa  trained with routeplan.train.train_loop, the CLI's own loop, writing
                     nothing. The greedy policy is checked at every snapshot (every 10 / 25
                     episodes on the mazes) with the loop's separate RNG, as in the scaling
                     experiment, to find when it becomes optimal for good.
  random             the same environment and the same number of episodes with epsilon = 1
                     and no learning: the lower bound. It has no policy to measure, so its
                     greedy columns stay empty.
  bfs                not run: it reads the map, so it is the reference (greedy / BFS = 1).

Snapshot episode numbers count trained episodes (snapshot at index ep -> ep + 1).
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
from pathlib import Path

import numpy as np

from routeplan.agent import run_episode
from routeplan.demo import make_maze
from routeplan.maps import GridMap, load_map
from routeplan.train import (TrainingSetup, load_config, normalize_config, resolve_map_path,
                             train_loop)

ROOT = Path(__file__).resolve().parents[3]
CLIFF_CONFIGS = {"q_learning": ROOT / "configs" / "cliff-q.yaml",
                 "sarsa": ROOT / "configs" / "cliff-sarsa.yaml",
                 "random": ROOT / "configs" / "cliff-q.yaml"}  # random: only env + episodes
MAZES = {"maze-15": (15, 800, 10), "maze-31": (31, 2000, 25)}  # size, episodes, check every
LOOP_RATIO = 0.05
MAZE_SEEDS = range(1, 6)
AGENT_SEEDS = range(4)
CLIFF_SEEDS = range(20)
ALGORITHMS = ("random", "q_learning", "sarsa")
LABELS = {"random": "Rastgele ajan", "q_learning": "Q-learning", "sarsa": "SARSA",
          "bfs": "BFS"}
KINDS = {"random": "alt sınır (öğrenmez)", "q_learning": "model (off-policy)",
         "sarsa": "model (on-policy)", "bfs": "üst sınır (haritayı bilir)"}
LAST = 100  # "last 100 episodes" window, as in metrics.json


@dataclass(frozen=True)
class Job:
    setting: str
    algorithm: str
    maze_seed: int | None
    agent_seed: int


@dataclass
class RunResult:
    setting: str
    algorithm: str
    maze_seed: int | None
    agent_seed: int
    episodes: int
    bfs_length: int
    greedy_reached: bool | None  # None: random agent, no policy
    greedy_length: int | None
    final_optimal: bool | None
    first_goal: int | None  # first training episode that reached G
    first_optimal: int | None  # first snapshot with greedy == BFS
    stable_optimal: int | None  # first snapshot after which every snapshot is optimal
    success_last: float  # share of the last 100 episodes that reached G
    steps_ratio_last: float | None  # mean steps / BFS over the successful ones among them
    return_last: float  # mean return of the last 100 episodes
    return_all: float  # mean return over the whole training
    falls_per_episode: float  # whole training (cliff only; 0 on mazes)
    env_steps: int
    duration_s: float


def build(job: Job) -> tuple[GridMap, dict]:
    if job.setting == "cliff":
        path = CLIFF_CONFIGS[job.algorithm]
        cfg = load_config(path) | {"seed": job.agent_seed}
        return load_map(resolve_map_path(cfg["map"], path)), cfg
    size, episodes, check_every = MAZES[job.setting]
    raw = {"map": "<bellek>", "seed": job.agent_seed, "episodes": episodes,
           "snapshot_every": check_every,
           "algorithm": "q_learning" if job.algorithm == "random" else job.algorithm}
    return make_maze(size, LOOP_RATIO, job.maze_seed), normalize_config(raw, source=job.setting)


def run_job(job: Job) -> RunResult:
    grid_map, cfg = build(job)
    setup = TrainingSetup.build(grid_map, cfg)
    bfs = setup.bfs_length
    n = cfg["episodes"]
    returns, steps, successes, falls = [], [], [], []
    started = time.perf_counter()

    if job.algorithm == "random":
        # epsilon = 1: every action is random; learn=False: Q stays as it was. Results are
        # reduced at once, a 31x31 run would otherwise keep ~8 M trajectory cells.
        for _ in range(n):
            r = run_episode(setup.env, setup.agent, 1.0, learn=False)
            returns.append(r.total_reward)
            steps.append(r.steps)
            successes.append(r.success)
            falls.append(r.falls)
        greedy_reached = greedy_length = final_optimal = None
        first_optimal = stable_optimal = None
    else:
        checks: list[tuple[int, bool]] = []

        def emit(event: dict) -> None:
            if event["type"] == "snapshot":
                checks.append((event["episode"] + 1,
                               event["greedy_reached_goal"] and event["greedy_length"] == bfs))

        loop = train_loop(setup, emit=emit)
        for e in loop.episode_events:
            returns.append(e["return"])
            steps.append(e["steps"])
            successes.append(e["success"])
            falls.append(e["falls"])
        greedy_reached = loop.greedy[-1] == grid_map.goal
        greedy_length = len(loop.greedy) - 1
        final_optimal = greedy_reached and greedy_length == bfs
        first_optimal = next((ep for ep, ok in checks if ok), None)
        stable_optimal = None
        for ep, ok in checks:
            if ok and stable_optimal is None:
                stable_optimal = ep
            elif not ok:
                stable_optimal = None  # broke again: stability restarts later
    duration = time.perf_counter() - started

    last_success = successes[-LAST:]
    last_ok_steps = [s for s, ok in zip(steps[-LAST:], last_success) if ok]
    return RunResult(
        job.setting, job.algorithm, job.maze_seed, job.agent_seed, n, bfs,
        greedy_reached, greedy_length, final_optimal,
        next((i + 1 for i, ok in enumerate(successes) if ok), None),
        first_optimal, stable_optimal,
        float(np.mean(last_success)),
        float(np.mean(last_ok_steps)) / bfs if last_ok_steps else None,
        float(np.mean(returns[-LAST:])), float(np.mean(returns)),
        float(np.mean(falls)), int(np.sum(steps)), round(duration, 3),
    )


def all_jobs() -> list[Job]:
    jobs = [Job(s, a, m, seed) for s in MAZES for a in ALGORITHMS
            for m in MAZE_SEEDS for seed in AGENT_SEEDS]
    jobs += [Job("cliff", a, None, seed) for a in ALGORITHMS for seed in CLIFF_SEEDS]
    # Longest first (31x31, random walks the longest) keeps the pool busy until the end.
    order = {"maze-31": 0, "maze-15": 1, "cliff": 2}
    return sorted(jobs, key=lambda j: (order[j.setting], j.algorithm != "random"))


# --- CSV ------------------------------------------------------------------------------------------


def _parse(field: str, value: str):
    if value == "":
        return None
    if field in ("setting", "algorithm"):
        return value
    if field in ("greedy_reached", "final_optimal"):
        return value == "True"
    if field in ("maze_seed", "agent_seed", "episodes", "bfs_length", "greedy_length",
                 "first_goal", "first_optimal", "stable_optimal", "env_steps"):
        return int(value)
    return float(value)


def read_csv(path: str) -> list[RunResult]:
    with open(path, newline="", encoding="utf-8") as f:
        return [RunResult(**{k: _parse(k, v) for k, v in row.items()})
                for row in csv.DictReader(f)]


def write_csv(results: list[RunResult], path: str) -> None:
    order = {a: i for i, a in enumerate(ALGORITHMS)}
    rows = sorted(results, key=lambda r: (r.setting, order[r.algorithm], r.maze_seed or 0,
                                          r.agent_seed))
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[x.name for x in fields_of(RunResult)])
        writer.writeheader()
        writer.writerows(asdict(r) for r in rows)


# --- tables ---------------------------------------------------------------------------------------


def _median_max(values: list[int | None]) -> str:
    known = [v for v in values if v is not None]
    missing = len(values) - len(known)
    if not known:
        return f"– ({missing} yok)"
    text = f"{statistics.median(known):g} / {max(known)}"
    return text + (f" ({missing} yok)" if missing else "")


def _mean(values: list[float | None], fmt: str) -> str:
    known = [v for v in values if v is not None]
    if not known:
        return "–"
    text = format(statistics.mean(known), fmt)
    return text + (f" ({len(known)}/{len(values)} run)" if len(known) < len(values) else "")


def _count(rs: list[RunResult], attr: str) -> str:
    return f"{sum(bool(getattr(r, attr)) for r in rs)}/{len(rs)}"


def maze_table(results: list[RunResult], setting: str) -> str:
    size, episodes, check_every = MAZES[setting]
    groups = {a: [r for r in results if r.setting == setting and r.algorithm == a]
              for a in ALGORITHMS}
    n = len(groups["q_learning"])
    bfs = statistics.mean(r.bfs_length for r in groups["q_learning"])
    out = [
        f"**{size}x{size}**, loop {LOOP_RATIO}, {episodes} episode, {n} run "
        f"(5 labirent × 4 seed), BFS ort. {bfs:.0f} adım, greedy kontrolü her {check_every} ep.",
        "",
        "| Yöntem | Tür | Greedy G'ye varıyor | Greedy = BFS | Greedy / BFS | "
        "Kalıcı optimal ep. (med / maks) | İlk varış ep. (med / maks) | "
        "Son 100: başarı | Son 100: adım / BFS | Son 100: ort. return | Ortam adımı / run | sn / run |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for a, rs in groups.items():
        learned = a != "random"
        ratio = (_mean([r.greedy_length / r.bfs_length if r.greedy_reached else None
                        for r in rs], ".2f") if learned else "–")
        out.append(
            f"| {LABELS[a]} | {KINDS[a]} "
            f"| {_count(rs, 'greedy_reached') if learned else '–'} "
            f"| {_count(rs, 'final_optimal') if learned else '–'} | {ratio} "
            f"| {_median_max([r.stable_optimal for r in rs]) if learned else '–'} "
            f"| {_median_max([r.first_goal for r in rs])} "
            f"| {statistics.mean(r.success_last for r in rs):.0%} "
            f"| {_mean([r.steps_ratio_last for r in rs], '.2f')} "
            f"| {statistics.mean(r.return_last for r in rs):.3f} "
            f"| {statistics.mean(r.env_steps for r in rs) / 1e6:.2f} M "
            f"| {statistics.mean(r.duration_s for r in rs):.1f} |"
        )
    out.append(f"| BFS | {KINDS['bfs']} | {n}/{n} | {n}/{n} | 1.00 | – | – | – | – | – "
               f"| 0 (haritayı okur) | ~0 |")
    return "\n".join(out)


def cliff_table(results: list[RunResult]) -> str:
    groups = {a: [r for r in results if r.setting == "cliff" and r.algorithm == a]
              for a in ALGORITHMS}
    any_run = groups["q_learning"][0]
    n = len(groups["q_learning"])
    out = [
        f"**Uçurum** (cliff-4x12), {any_run.episodes} episode, {n} seed, sabit ε = 0.1 "
        f"(rastgele ajan ε = 1), BFS {any_run.bfs_length} adım",
        "",
        "| Yöntem | Tür | Greedy uzunluk (seed sayısı) | Greedy = BFS | Son 100: başarı "
        "| Son 100: ort. return | Ort. return (tüm eğitim) | Düşme / episode (tüm eğitim) "
        "| Ortam adımı / run | sn / run |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for a, rs in groups.items():
        learned = a != "random"
        lengths = [r.greedy_length for r in rs]
        hist = (", ".join(f"{v}: {lengths.count(v)}" for v in sorted(set(lengths)))
                if learned else "–")
        out.append(
            f"| {LABELS[a]} | {KINDS[a]} | {hist} "
            f"| {_count(rs, 'final_optimal') if learned else '–'} "
            f"| {statistics.mean(r.success_last for r in rs):.0%} "
            f"| {statistics.mean(r.return_last for r in rs):.3f} "
            f"| {statistics.mean(r.return_all for r in rs):.3f} "
            f"± {statistics.stdev(r.return_all for r in rs):.3f} "
            f"| {statistics.mean(r.falls_per_episode for r in rs):.3f} "
            f"| {statistics.mean(r.env_steps for r in rs) / 1e6:.2f} M "
            f"| {statistics.mean(r.duration_s for r in rs):.2f} |"
        )
    out.append(f"| BFS | {KINDS['bfs']} | {any_run.bfs_length}: {n} | {n}/{n} | – | – | – | – "
               f"| 0 | ~0 |")
    return "\n".join(out)


def paired(results: list[RunResult], setting: str) -> str:
    """Q-learning vs SARSA on the same (maze, seed): the agent RNG starts the same."""
    key = lambda r: (r.maze_seed, r.agent_seed)  # noqa: E731
    q = {key(r): r for r in results if r.setting == setting and r.algorithm == "q_learning"}
    s = {key(r): r for r in results if r.setting == setting and r.algorithm == "sarsa"}
    pairs = [(q[k], s[k]) for k in sorted(q) if k in s]
    same_len = sum(a.greedy_length == b.greedy_length for a, b in pairs)
    known = [(a.stable_optimal, b.stable_optimal) for a, b in pairs
             if a.stable_optimal is not None and b.stable_optimal is not None]
    faster = sum(a < b for a, b in known)
    equal = sum(a == b for a, b in known)
    slower = sum(a > b for a, b in known)
    return (f"{setting}: aynı (labirent, seed) çiftlerinde son greedy uzunluğu eşit "
            f"{same_len}/{len(pairs)}; kalıcı optimal Q-learning daha erken {faster}, "
            f"eşit {equal}, daha geç {slower} (ikisi de kalıcı optimal olan "
            f"{len(known)} çift)")


def failures(results: list[RunResult]) -> str:
    bad = [r for r in results if r.setting != "cliff" and r.final_optimal is False]
    if not bad:
        return "Labirentlerde Q-learning ve SARSA'nın bütün run'ları sonda optimal."
    lines = ["Labirentte sonda optimal olmayan run'lar (ayar, algoritma, labirent, seed: "
             "greedy / BFS):"]
    for r in bad:
        got = r.greedy_length if r.greedy_reached else f"{r.greedy_length} (G'ye varmıyor)"
        lines.append(f"  {r.setting}, {r.algorithm}, s{r.maze_seed}, a{r.agent_seed}: "
                     f"{got} / {r.bfs_length}")
    return "\n".join(lines)


# --- CLI ------------------------------------------------------------------------------------------


def sweep(workers: int | None) -> list[RunResult]:
    jobs = all_jobs()
    print(f"{len(jobs)} run, {workers} işçi süreç", flush=True)
    started = time.perf_counter()
    results: list[RunResult] = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_job, job) for job in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            results.append(fut.result())
            if i % 20 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} bitti ({time.perf_counter() - started:.0f} sn)",
                      flush=True)
    print(f"Toplam süre: {time.perf_counter() - started:.0f} sn\n")
    return results


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", help="write every run to this CSV file")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--from-csv", help="print the tables of an earlier --csv, no training")
    args = parser.parse_args(argv)

    results = read_csv(args.from_csv) if args.from_csv else sweep(args.workers)
    if args.csv and not args.from_csv:
        write_csv(results, args.csv)
        print(f"CSV: {args.csv}\n")

    for setting in MAZES:
        print(maze_table(results, setting), "\n")
    print(cliff_table(results), "\n")
    for setting in (*MAZES, "cliff"):
        print(paired(results, setting))
    print()
    print(failures(results))


if __name__ == "__main__":
    main()
