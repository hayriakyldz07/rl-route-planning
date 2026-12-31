"""Slide figures (Phase 3, step 6) -> docs/sunum/img/.

    python docs/sunum/export_figures.py                 # every figure (~2 min)
    python docs/sunum/export_figures.py --only film gif # some of them (names below)

Deterministic: fixed maze and agent seeds, the same training loop as the CLI and the demo
page. The comparison figure reads the CSV of docs/experiments/scripts/algo_compare.py and the
scaling figure the CSV of the Phase 2 scaling experiment; nothing else is read or written.

Colours follow routeplan.plots: Q-learning = categorical slot 1 (blue), SARSA = slot 2
(orange), the random agent grey (a reference, not a model), values on the one-hue blue ramp.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

import numpy as np
from matplotlib.colors import Normalize

from routeplan import demo, plots
from routeplan.bfs import shortest_path_length
from routeplan.maps import ACTION_DELTAS, Cell, GridMap, load_map
from routeplan.train import TrainingSetup, load_config, normalize_config, train_loop

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "sunum" / "img"
COMPARE_CSV = ROOT / "docs" / "experiments" / "data" / "2026-12-24-algoritma-karsilastirma.csv"
SCALING_CSV = ROOT / "docs" / "experiments" / "data" / "2026-12-22-olcekleme.csv"

FONT = 12  # slide text: larger than the run PNGs (8 pt)
TICK = 11
COLORS = {"random": "#8c8c8c", "q_learning": plots.SERIES, "sarsa": demo.PATH_MARK}
LABELS = {"random": "Random agent", "q_learning": "Q-learning", "sarsa": "SARSA"}
DEMO_MAZE = (0.05, 1)  # loop ratio, maze seed: the page's default maze ("Labirent #1")
COLLAPSE = (5, 0)  # maze seed, agent seed of the traced SARSA collapse (31x31)


def _style(ax) -> None:
    plots._style_axes(ax)
    ax.tick_params(labelsize=TICK)
    ax.yaxis.label.set_size(FONT)
    ax.xaxis.label.set_size(FONT)


def _save(fig, name: str) -> Path:
    path = plots.save_figure(fig, OUT / name)
    print(f"  {path.relative_to(ROOT)}")
    return path


def _free(grid_map: GridMap) -> int:
    return demo.free_cells(grid_map)


# --- 1. map set ---------------------------------------------------------------------------------


def map_set() -> None:
    names = {"4x4.txt": "Grid 4×4", "8x8.txt": "Grid 8×8",
             "maze-15x15-s1-l05.txt": "Maze 15×15", "maze-31x31-s1-l05.txt": "Maze 31×31",
             "cliff-4x12.txt": "Cliff 4×12"}
    maps = [load_map(ROOT / "maps" / n) for n in names]
    fig = plots._new_figure(15, 3.6)
    axes = fig.subplots(1, len(maps), gridspec_kw={"width_ratios": [1, 1, 1, 1, 1.9]})
    for ax, m, title in zip(axes, maps, names.values()):
        demo.draw_grid(ax, m, fontsize=FONT)
        ax.set_title(f"{title}\n{_free(m)} free cells · BFS {shortest_path_length(m)}",
                     loc="left", color=plots.INK, fontsize=FONT, linespacing=1.4)
    _save(fig, "harita-seti.png")


def problem_maze() -> None:
    """The demo's default maze, empty: the problem slide's picture (the agent's view: none)."""
    loop, maze_seed = DEMO_MAZE
    m = demo.make_maze(15, loop, maze_seed)
    _save(demo.value_frame_figure(m, None, None, width_in=5.0, fontsize=FONT + 2),
          "labirent-15x15.png")


# --- 2-3. film strips and the value-spreading GIF --------------------------------------------------


def demo_run(size: int) -> demo.DemoRun:
    loop, maze_seed = DEMO_MAZE
    episodes = demo.DEMO_EPISODES[(size, loop)]
    return demo.train_in_memory(demo.make_maze(size, loop, maze_seed), episodes)


LEGEND_TEXT = ("colour: Q value of the cell's best move (dark = close to G, high; same scale "
               "in every frame) · grey: never updated · orange outline: greedy path (ε = 0)")


def film_strips() -> None:
    for size in (15, 31):
        run = demo_run(size)
        frames = demo.film_frames(run.snapshots, run.bfs_length)
        norm = demo.value_norm(run.snapshots, run.grid_map, run.q_init)
        fig = demo.film_strip_figure(run, frames, norm, ncols=4,
                                     panel_in=3.4 if size == 15 else 3.8, fontsize=FONT)
        fig.supxlabel(LEGEND_TEXT, color=plots.INK_2, fontsize=TICK)
        fig.suptitle(f"Maze #{DEMO_MAZE[1]} · {size}×{size} · BFS {run.bfs_length} steps · "
                     f"{run.episodes:,} episodes of Q-learning", x=0.01, ha="left",
                     color=plots.INK, fontsize=FONT + 1)
        _save(fig, f"film-seridi-{size}x{size}.png")


def value_gif() -> None:
    run = demo_run(15)
    norm = demo.value_norm(run.snapshots, run.grid_map, run.q_init)
    path = demo.save_gif(run, norm, OUT / "deger-yayilmasi-15x15.gif")
    print(f"  {path.relative_to(ROOT)} ({len(run.snapshots)} frames)")
    last = run.snapshots[-1]
    fig = demo.value_frame_figure(run.grid_map, last.q, last.path, norm, run.q_init,
                                  title=f"Last frame · {demo.path_caption(last, run.bfs_length)} "
                                        f"· BFS {run.bfs_length}")
    _save(fig, "deger-yayilmasi-15x15-son.png")


# --- 4. algorithm comparison -----------------------------------------------------------------------


def read_compare() -> list[dict]:
    if not COMPARE_CSV.exists():
        raise SystemExit(f"{COMPARE_CSV.relative_to(ROOT)} is missing: run algo_compare.py "
                         "with --csv first (docs/experiments/2026-12-24-algoritma-karsilastirma.md)")
    with open(COMPARE_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _bars(ax, groups: list[str], series: dict[str, list[float]], fmt: str) -> None:
    width = 0.24
    offsets = [(i - (len(series) - 1) / 2) * width for i in range(len(series))]
    x = np.arange(len(groups))
    for (key, values), off in zip(series.items(), offsets):
        bars = ax.bar(x + off, values, width=width * 0.88, color=COLORS[key], label=LABELS[key])
        for bar, value in zip(bars, values):
            ax.annotate(format(value, fmt), (bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom",
                        fontsize=TICK - 1, color=plots.INK)
    ax.set_xticks(x, groups)
    ax.set_ylim(0, 112)
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100 %"])
    ax.grid(axis="x", visible=False)


def algo_compare() -> None:
    rows = read_compare()

    def share(setting: str, algorithm: str, column: str) -> float:
        rs = [r for r in rows if r["setting"] == setting and r["algorithm"] == algorithm]
        if column == "final_optimal":
            return 100 * sum(r[column] == "True" for r in rs) / len(rs)
        return 100 * statistics.mean(float(r[column]) for r in rs)

    fig = plots._new_figure(13, 4.6)
    left, right = fig.subplots(1, 2, gridspec_kw={"width_ratios": [2, 3]})
    for ax in (left, right):
        _style(ax)
    mazes = ["maze-15", "maze-31"]
    _bars(left, ["15×15", "31×31"],
          {a: [share(s, a, "final_optimal") for s in mazes] for a in ("q_learning", "sarsa")},
          ".0f")
    left.set_title("Greedy path = BFS after training\n(% of 20 runs; the random agent "
                   "has no policy)", loc="left", color=plots.INK, fontsize=FONT)
    settings = ["maze-15", "maze-31", "cliff"]
    _bars(right, ["15×15", "31×31", "Cliff"],
          {a: [share(s, a, "success_last") for s in settings]
           for a in ("random", "q_learning", "sarsa")}, ".0f")
    right.set_title("Goal reached in the last 100 training episodes\n(with ε, exploration "
                    "included; mean of 20 runs, %)", loc="left", color=plots.INK, fontsize=FONT)
    right.legend(frameon=False, fontsize=TICK, labelcolor=plots.INK, loc="upper left",
                 bbox_to_anchor=(1.0, 1.0))
    _save(fig, "algo-karsilastirma.png")


# --- 5. SARSA collapse ------------------------------------------------------------------------------


def _train_maze(algorithm: str, maze_seed: int, seed: int, size: int = 31, episodes: int = 2000,
                ) -> tuple[GridMap, TrainingSetup, list[dict], list[Cell]]:
    grid_map = demo.make_maze(size, 0.05, maze_seed)
    cfg = normalize_config({"map": "<bellek>", "seed": seed, "episodes": episodes,
                            "snapshot_every": episodes, "algorithm": algorithm}, source="export")
    setup = TrainingSetup.build(grid_map, cfg)
    loop = train_loop(setup)
    return grid_map, setup, loop.episode_events, loop.greedy


def sarsa_collapse() -> None:
    maze_seed, seed = COLLAPSE
    runs = {a: _train_maze(a, maze_seed, seed) for a in ("q_learning", "sarsa")}
    window = 50

    fig = plots._new_figure(11, 5.6)
    top, bottom = fig.subplots(2, 1, sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    for ax in (top, bottom):
        _style(ax)
    for a, (_, _, events, _) in runs.items():
        success = 100 * plots.moving_average([e["success"] for e in events], window)
        ep = np.arange(1, len(events) + 1)
        top.plot(ep, success, color=COLORS[a], linewidth=2, solid_capstyle="round")
        top.annotate(LABELS[a], (ep[-1], success[-1]), xytext=(6, 0), textcoords="offset points",
                     va="center", fontsize=FONT, color=plots.INK)
    sarsa_success = plots.moving_average([e["success"] for e in runs["sarsa"][2]], window)
    collapse_ep = int(np.argmax(sarsa_success[300:] < 0.5)) + 300 + 1
    top.annotate(f"collapse: ep ~{collapse_ep}, ε ≈ "
                 f"{runs['sarsa'][2][collapse_ep - 1]['epsilon']:.2f}",
                 (collapse_ep, 50), xytext=(30, 25), textcoords="offset points", fontsize=TICK,
                 color=plots.INK, arrowprops={"arrowstyle": "-", "color": plots.INK_2, "lw": 1})
    top.set_ylim(0, 105)
    top.set_ylabel("Episodes reaching\nthe goal (%)")
    top.set_title(f"31×31 maze #{maze_seed}, agent seed {seed} · BFS "
                  f"{runs['sarsa'][1].bfs_length} steps · {window}-episode moving average",
                  loc="left", color=plots.INK_2, fontsize=TICK)
    eps = [e["epsilon"] for e in runs["sarsa"][2]]
    bottom.plot(np.arange(1, len(eps) + 1), eps, color=plots.INK_2, linewidth=2)
    bottom.set_ylim(0, 1.05)
    bottom.set_ylabel("ε")
    bottom.set_xlabel("Episode")
    _save(fig, "sarsa-cokus.png")

    # Where the two policies end: one shared value scale, so SARSA's washed-out values show.
    grid_map = runs["q_learning"][0]
    qs = {a: r[1].agent.q for a, r in runs.items()}
    values = []
    for q in qs.values():
        v = q.max(axis=1).reshape(grid_map.height, grid_map.width)
        mask = demo.updated_mask(grid_map, q, 0.0)
        values += [v[c] for c in demo._shown_cells(grid_map) if mask[c]]
    norm = Normalize(min(values), max(values), clip=True)
    fig = plots._new_figure(12, 6.6)
    axes = fig.subplots(1, 2)
    for ax, (a, (_, setup, _, greedy)) in zip(axes, runs.items()):
        demo.draw_grid(ax, grid_map, qs[a], greedy, norm, fontsize=FONT)
        reached = greedy[-1] == grid_map.goal
        if reached:
            what = f"{len(greedy) - 1} steps (BFS {setup.bfs_length})"
        else:
            seen: dict[Cell, int] = {}
            start = 0
            for i, cell in enumerate(greedy):  # the first cell visited twice opens the loop
                if cell in seen:
                    start = seen[cell]
                    break
                seen[cell] = i
            cycle = len(set(greedy[start:]))
            what = f"after {start} steps it cycles between {cycle} cells, never reaches G"
        ax.set_title(f"{LABELS[a]} · {what}", loc="left", color=plots.INK, fontsize=FONT)
    fig.supxlabel("colour: max Q, same scale in both panels (dark = high) · orange outline: "
                  "greedy path at the end of training", color=plots.INK_2, fontsize=TICK)
    _save(fig, "sarsa-cokus-politika.png")


# --- 6. cliff paths ---------------------------------------------------------------------------------


def _next_to_cliff(grid_map: GridMap, cell: Cell) -> bool:
    r, c = cell
    return any((r + dr, c + dc) in grid_map.cliffs for dr, dc in ACTION_DELTAS)


def cliff_paths() -> None:
    fig = plots._new_figure(13, 3.2)
    axes = fig.subplots(1, 2)
    for ax, (a, name) in zip(axes, (("q_learning", "cliff-q.yaml"),
                                    ("sarsa", "cliff-sarsa.yaml"))):
        cfg_path = ROOT / "configs" / name
        cfg = load_config(cfg_path)
        grid_map = load_map(ROOT / cfg["map"])
        loop = train_loop(TrainingSetup.build(grid_map, cfg))
        path = loop.greedy
        edge = sum(_next_to_cliff(grid_map, p) and _next_to_cliff(grid_map, n)
                   for p, n in zip(path, path[1:]))
        demo.draw_grid(ax, grid_map, path=path, fontsize=FONT)
        ax.set_title(f"{LABELS[a]} · {len(path) - 1} steps · {edge} steps along the cliff edge",
                     loc="left", color=plots.INK, fontsize=FONT)
    fig.supxlabel(f"seed {cfg['seed']} · {cfg['episodes']:,} episodes · constant ε = "
                  f"{cfg['epsilon']['start']} · ~ cliff: −1 and back to S · BFS 13",
                  color=plots.INK_2, fontsize=TICK)
    _save(fig, "ucurum-yollar.png")


# --- 7. scaling -------------------------------------------------------------------------------------


def scaling() -> None:
    with open(SCALING_CSV, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if float(r["q_init"]) == 0.0]
    fig = plots._new_figure(9, 5)
    ax = fig.add_subplot()
    _style(ax)
    ax.grid(axis="x", color=plots.GRIDLINE, linewidth=0.8)
    missing = 0
    for size, marker in ((15, "o"), (31, "s")):
        rs = [r for r in rows if int(r["size"]) == size]
        ok = [r for r in rs if r["stable_optimal"]]
        missing += len(rs) - len(ok)
        ax.scatter([int(r["bfs_length"]) for r in ok], [int(r["stable_optimal"]) for r in ok],
                   s=46, marker=marker, color=plots.SERIES, alpha=0.75,
                   edgecolors=plots.SURFACE, linewidths=1.5, label=f"{size}×{size}")
    ax.set_xlabel("Shortest path length (BFS, steps)")
    ax.set_ylabel("Episode where it stays optimal")
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=TICK, labelcolor=plots.INK, loc="upper left")
    ax.set_title(f"Q-learning, {len(rows) - missing} runs: 2 sizes × 3 loop ratios × 5 mazes "
                 f"× 4 seeds\n({missing} runs not optimal at the end are not shown)",
                 loc="left", color=plots.INK_2, fontsize=TICK)
    _save(fig, "olcekleme.png")


FIGURES = {"harita": map_set, "labirent": problem_maze, "film": film_strips, "gif": value_gif,
           "karsilastirma": algo_compare, "cokus": sarsa_collapse, "ucurum": cliff_paths,
           "olcekleme": scaling}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=list(FIGURES), help="figures to make")
    args = parser.parse_args(argv)
    if "karsilastirma" in (args.only or FIGURES) and not COMPARE_CSV.exists():
        print(f"error: {COMPARE_CSV.relative_to(ROOT)} is missing: run "
              "docs/experiments/scripts/algo_compare.py --csv first", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    for name in args.only or FIGURES:
        print(name)
        FIGURES[name]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
