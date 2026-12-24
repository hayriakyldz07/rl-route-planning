"""Why does SARSA collapse on some 31x31 mazes? (Phase 3, step 5, follow-up of algo_compare)

    python docs/experiments/scripts/sarsa_collapse.py

In algo_compare, SARSA never reached G at the end on mazes 3 and 5 (7 of their 8 runs), while
Q-learning was optimal on all of them. Tracing one run shows a collapse: SARSA first succeeds
(~90 % of episodes), then within ~100 episodes the greedy policy starts ping-ponging between
two cells next to S, every action there is worth ~ -1.13, and G is never reached again.

Hypothesis. With gamma = 0.99, never reaching G is worth about -0.01 / (1 - gamma) = -1 and
reaching it after d steps 2 * gamma**d - 1. Q-learning learns the greedy policy's value
(d = the real ~100-130 steps: clearly above -1). SARSA learns the value of the epsilon-greedy
policy it follows; while epsilon is ~0.2-0.3 random moves send it into dead ends and the
expected d grows towards ~1000, where gamma**d ~ 0: near S every action looks like -1 and
noise picks a loop. Once the greedy policy loops next to S, epsilon = 0.05 rarely gets out,
G is not reached again and no new information comes in.

Two predictions, tested on the same 8 (maze, seed) pairs:
  (1) gamma = 0.999 (a ~10x longer horizon) removes the collapse.
  (2) epsilon reaching its end value sooner (decay_fraction 0.3 instead of 0.7, so the
      epsilon-greedy policy is close to greedy earlier) makes it rarer.
Q-learning with the same changes is run as a control.
"""

from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from algo_compare import LOOP_RATIO, MAZES  # noqa: E402

from routeplan.demo import make_maze  # noqa: E402
from routeplan.train import TrainingSetup, normalize_config, train_loop  # noqa: E402

PAIRS = [(m, s) for m in (3, 5) for s in range(4)]
VARIANTS = {
    "temel (γ 0.99, decay 0.7)": {},
    "γ = 0.999": {"gamma": 0.999},
    "decay_fraction = 0.3": {"epsilon": {"decay_fraction": 0.3}},
}


def run(args: tuple[str, str, int, int]) -> tuple[str, str, int, int, bool, bool, float]:
    variant, algorithm, maze_seed, seed = args
    size, episodes, check_every = MAZES["maze-31"]
    raw = {"map": "<bellek>", "seed": seed, "episodes": episodes,
           "snapshot_every": check_every, "algorithm": algorithm, **VARIANTS[variant]}
    grid_map = make_maze(size, LOOP_RATIO, maze_seed)
    setup = TrainingSetup.build(grid_map, normalize_config(raw, source=variant))
    loop = train_loop(setup)
    reached = loop.greedy[-1] == grid_map.goal
    optimal = reached and len(loop.greedy) - 1 == setup.bfs_length
    last = loop.episode_events[-100:]
    success = sum(e["success"] for e in last) / len(last)
    return variant, algorithm, maze_seed, seed, reached, optimal, success


def main() -> None:
    jobs = [(v, a, m, s) for v in VARIANTS for a in ("sarsa", "q_learning") for m, s in PAIRS]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        results = list(pool.map(run, jobs))
    print(f"31x31, loop {LOOP_RATIO}, 2000 episode, labirent 3 ve 5 × ajan seed 0-3 "
          f"({len(PAIRS)} run)\n")
    print("| Değişiklik | Algoritma | Greedy G'ye varıyor | Greedy = BFS | Son 100: başarı (ort.) |")
    print("|---|---|---|---|---|")
    for v in VARIANTS:
        for a in ("sarsa", "q_learning"):
            rs = [r for r in results if r[0] == v and r[1] == a]
            print(f"| {v} | {a} | {sum(r[4] for r in rs)}/{len(rs)} | {sum(r[5] for r in rs)}/{len(rs)} "
                  f"| {sum(r[6] for r in rs) / len(rs):.0%} |")


if __name__ == "__main__":
    main()
