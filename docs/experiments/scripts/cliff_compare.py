"""Cliff experiment (Phase 2, step 6): Q-learning vs SARSA on the cliff walk.

    python docs/experiments/scripts/cliff_compare.py [--plot docs/images/cliff-compare.png]
    python docs/experiments/scripts/cliff_compare.py --episodes 500 --alpha 0.5   # tuning

Trains configs/cliff-q.yaml and configs/cliff-sarsa.yaml with 20 seeds each (0-19), using
the same code path as routeplan.train (env + agent + run_episode, the config's own values)
but writing no run directory. Then checks the three predictions of decision #19
(docs/specs/faz-2.md, ADR 0017):

  (a) Q-learning's greedy path == BFS (along the cliff edge).
  (b) SARSA's greedy path is longer than BFS and does not walk along the cliff:
      it has no "edge step", i.e. no step whose both cells are next to a cliff.
  (c) Over the whole training SARSA's mean return is higher and it falls less.

(b) is defined by edge steps rather than "never touches a cliff-adjacent cell": a safe path
must still come down to G, which itself sits next to the last cliff, and may do so one cell
early. What makes a path risky is walking *along* the edge, where every step can slip.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from routeplan.agent import EpsilonSchedule, QLearningAgent, run_episode
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.maps import ACTION_DELTAS, Cell, GridMap, load_map
from routeplan.train import load_config, resolve_map_path

ROOT = Path(__file__).resolve().parents[3]
CONFIGS = {"q_learning": ROOT / "configs" / "cliff-q.yaml",
           "sarsa": ROOT / "configs" / "cliff-sarsa.yaml"}
SEEDS = range(20)


@dataclass
class SeedResult:
    algorithm: str
    seed: int
    path: list[Cell]  # greedy path after training
    reached: bool
    edge_steps: int
    returns: list[float]
    falls: list[int]

    @property
    def greedy_length(self) -> int:
        return len(self.path) - 1

    @property
    def mean_return(self) -> float:
        return float(np.mean(self.returns))

    @property
    def mean_falls(self) -> float:
        return float(np.mean(self.falls))


def next_to_cliff(grid_map: GridMap, cell: Cell) -> bool:
    r, c = cell
    return any((r + dr, c + dc) in grid_map.cliffs for dr, dc in ACTION_DELTAS)


def edge_steps(grid_map: GridMap, path: list[Cell]) -> int:
    """Steps whose start and end cell are both next to a cliff (walking along the edge)."""
    return sum(next_to_cliff(grid_map, a) and next_to_cliff(grid_map, b)
               for a, b in zip(path, path[1:]))


def train_once(algorithm: str, seed: int, overrides: dict | None = None) -> SeedResult:
    cfg_path = CONFIGS[algorithm]
    cfg = load_config(cfg_path) | (overrides or {})
    grid_map = load_map(resolve_map_path(cfg["map"], cfg_path))
    env = GridWorldEnv(grid_map, rewards=cfg["rewards"], max_steps_factor=cfg["max_steps_factor"])
    agent = QLearningAgent(env.observation_space.n, env.action_space.n, cfg["alpha"],
                           cfg["gamma"], seed=seed, q_init=cfg["q_init"])
    schedule = EpsilonSchedule(n_episodes=cfg["episodes"], **cfg["epsilon"])
    returns, falls = [], []
    for ep in range(cfg["episodes"]):
        result = run_episode(env, agent, schedule(ep), algorithm=cfg["algorithm"])
        returns.append(result.total_reward)
        falls.append(result.falls)
    path = agent.greedy_path(env)  # agent's own RNG, as at the end of routeplan.train
    return SeedResult(algorithm, seed, path, path[-1] == grid_map.goal,
                      edge_steps(grid_map, path), returns, falls)


def path_picture(grid_map: GridMap, path: list[Cell]) -> str:
    rows = [list(line) for line in grid_map.to_lines()]
    for r, c in path:
        if rows[r][c] == ".":
            rows[r][c] = "*"
    return "\n".join(" ".join(row) for row in rows)


def plot(results: dict[str, list[SeedResult]], out: Path) -> None:
    from routeplan.plots import (INK_2, SERIES, _new_figure, _style_axes, moving_average,
                                 save_figure)

    colors = {"q_learning": SERIES, "sarsa": "#f47230"}  # categorical slots 1 and 2
    labels = {"q_learning": "Q-learning", "sarsa": "SARSA"}
    window, warmup = 50, 100
    fig = _new_figure(7.0, 4.6)
    axes = fig.subplots(2, 1, sharex=True)
    for ax, key, label in zip(axes, ("returns", "falls"), ("Return", "Cliff falls")):
        _style_axes(ax)
        ax.set_ylabel(label)
        steady = []
        for algorithm, rs in results.items():
            mean = np.mean([getattr(r, key) for r in rs], axis=0)  # average over seeds
            smooth = moving_average(mean, window)
            ax.plot(smooth, color=colors[algorithm], linewidth=2, label=labels[algorithm])
            steady.append(smooth[warmup:])
        # The first episodes (random walk, many falls) are off the scale on purpose:
        # fitting them would flatten the steady-state gap this figure is about.
        lo, hi = float(np.min(steady)), float(np.max(steady))
        pad = 0.15 * (hi - lo)
        ax.set_ylim(lo - pad, hi + pad)
    axes[0].legend(frameon=False, fontsize=8, labelcolor=INK_2, loc="lower right")
    axes[1].set_xlabel("Episode")
    axes[0].set_title(f"cliff-4x12 · ε = 0.1 · mean of {len(SEEDS)} seeds, moving average "
                      f"({window} ep.) · first ~{warmup} episodes off-scale",
                      loc="left", color=INK_2, fontsize=8)
    save_figure(fig, out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plot", help="also save a return / falls comparison PNG here")
    parser.add_argument("--episodes", type=int, help="override the configs' episodes")
    parser.add_argument("--alpha", type=float, help="override the configs' alpha")
    args = parser.parse_args(argv)

    overrides = {k: v for k, v in (("episodes", args.episodes), ("alpha", args.alpha))
                 if v is not None}
    cfg = load_config(CONFIGS["q_learning"]) | overrides
    grid_map = load_map(resolve_map_path(cfg["map"], CONFIGS["q_learning"]))
    bfs = shortest_path_length(grid_map)
    results = {alg: [train_once(alg, s, overrides) for s in SEEDS] for alg in CONFIGS}

    print(f"Harita {grid_map.name} | BFS {bfs} | her algoritma {len(SEEDS)} seed, "
          f"{cfg['episodes']} episode, α = {cfg['alpha']}, ε = {cfg['epsilon']['start']}\n")
    print("| algoritma | greedy uzunluk (seed sayısı) | kenar adımı (seed sayısı) "
          "| ort. return (tüm eğitim) | ort. düşme / episode | toplam düşme / run |")
    print("|---|---|---|---|---|---|")
    def hist(vals: list[int]) -> str:
        return ", ".join(f"{v}: {vals.count(v)}" for v in sorted(set(vals)))

    for alg, rs in results.items():
        print(f"| {alg} | {hist([r.greedy_length for r in rs])} "
              f"| {hist([r.edge_steps for r in rs])} "
              f"| {statistics.mean(r.mean_return for r in rs):.3f} "
              f"± {statistics.stdev(r.mean_return for r in rs):.3f} "
              f"| {statistics.mean(r.mean_falls for r in rs):.3f} "
              f"| {statistics.mean(sum(r.falls) for r in rs):.1f} |")

    q, sarsa = results["q_learning"], results["sarsa"]
    a = sum(r.reached and r.greedy_length == bfs for r in q)
    b = sum(r.reached and r.greedy_length > bfs and r.edge_steps == 0 for r in sarsa)
    c_return = sum(s.mean_return > ql.mean_return for s, ql in zip(sarsa, q))
    c_falls = sum(s.mean_falls < ql.mean_falls for s, ql in zip(sarsa, q))
    c = (statistics.mean(r.mean_return for r in sarsa) > statistics.mean(r.mean_return for r in q)
         and statistics.mean(r.mean_falls for r in sarsa) < statistics.mean(r.mean_falls for r in q))
    n = len(SEEDS)
    print()
    print(f"(a) Q-learning greedy == BFS:                         {a}/{n}")
    print(f"(b) SARSA greedy > BFS ve kenar adımı yok:            {b}/{n}")
    print(f"(c) SARSA ort. return daha yüksek, daha az düşüyor:  {'evet' if c else 'HAYIR'} "
          f"(aynı seed çiftlerinde return {c_return}/{n}, düşme {c_falls}/{n})")

    for alg, rs in results.items():
        print(f"\n{alg}, seed 0 greedy yol ({rs[0].greedy_length} adım):")
        print(path_picture(grid_map, rs[0].path))

    if args.plot:
        plot(results, Path(args.plot))
        print(f"\nGrafik: {args.plot}")
    ok = a == n and b == n and c
    print("\nSonuç:", "üç öngörü de sağlandı" if ok else "en az bir öngörü sağlanmadı")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
