"""Building blocks of the live demo page (Phase 3, ADR 0018). No Streamlit here.

The page generates a maze in memory, trains on it in memory with the same loop as the CLI
(train_loop) and tells the story of one run: how the max-Q values spread out from G and
how the greedy path gets shorter. Nothing is written to disk.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
from matplotlib.colors import Normalize, to_hex

from routeplan import plots
from routeplan.agent import QLearningAgent
from routeplan.env import GridWorldEnv
from routeplan.maps import Cell, GridMap, parse_map
from routeplan.mazegen import generate_maze
from routeplan.train import TrainingSetup, normalize_config, train_loop

SIZES = (9, 15, 31)
LOOPS = {"Tek yol": 0.0, "Az döngü": 0.05, "Çok döngü": 0.25}
# Episodes per (size, loop_ratio): the smallest candidate with 20/20 optimal runs
# (5 mazes x 4 agent seeds) plus one step of margin. Set by demo_episodes.py, see
# docs/experiments/2026-12-22-demo-episodes.md.
DEMO_EPISODES: dict[tuple[int, float], int] = {
    (9, 0.0): 300, (9, 0.05): 300, (9, 0.25): 300,
    (15, 0.0): 800, (15, 0.05): 800, (15, 0.25): 800,
    (31, 0.0): 2000, (31, 0.05): 2000, (31, 0.25): 2000,
}
AGENT_SEED = 42
N_FRAMES = 40  # snapshots per demo run
MAZE_SEED_RANGE = (1, 9999)
PATH_MARK = "#f47230"  # orange outline of the greedy path (same as the dashboard)
UNVISITED = "#dcdcdc"  # cells whose Q-row was never updated


# --- maze and training ------------------------------------------------------------------------------


def make_maze(size: int, loop_ratio: float, maze_seed: int) -> GridMap:
    lines = generate_maze(size, maze_seed, loop_ratio)
    return parse_map("\n".join(lines), name=f"labirent-{size}x{size}-#{maze_seed}")


def demo_config(episodes: int, seed: int = AGENT_SEED, **overrides: Any) -> dict[str, Any]:
    """The maze configs' settings (all defaults) with the demo's episode count."""
    raw = {"map": "<bellek>", "seed": seed, "episodes": episodes,
           "snapshot_every": max(1, episodes // N_FRAMES), **overrides}
    return normalize_config(raw, source="demo")


def greedy_rollout(grid_map: GridMap, cfg: dict[str, Any], q: np.ndarray,
                   rng: np.random.Generator) -> list[Cell]:
    """Greedy (epsilon = 0) path of a Q-table; `rng` only breaks ties."""
    env = GridWorldEnv(grid_map, rewards=cfg["rewards"], max_steps_factor=cfg["max_steps_factor"])
    agent = QLearningAgent(env.observation_space.n, env.action_space.n, cfg["alpha"],
                           cfg["gamma"], q_init=cfg["q_init"])
    agent.q = np.asarray(q, dtype=np.float64)
    return agent.greedy_path(env, rng=rng)


@dataclass
class Snapshot:
    episode: int
    q: np.ndarray
    path: list[Cell]
    reached: bool
    epsilon: float | None = None

    @property
    def length(self) -> int:
        return len(self.path) - 1


@dataclass
class DemoRun:
    grid_map: GridMap
    cfg: dict[str, Any]
    bfs_length: int
    snapshots: list[Snapshot]
    greedy: list[Cell]  # final greedy path, as the CLI measures it
    duration_s: float
    env_steps: int

    @property
    def episodes(self) -> int:
        return self.cfg["episodes"]

    @property
    def reached(self) -> bool:
        return self.greedy[-1] == self.grid_map.goal

    @property
    def length(self) -> int:
        return len(self.greedy) - 1

    @property
    def optimal(self) -> bool:
        return self.reached and self.length == self.bfs_length

    @property
    def q_init(self) -> float:
        return self.cfg["q_init"]


def train_in_memory(grid_map: GridMap, episodes: int, seed: int = AGENT_SEED,
                    progress: Callable[[int, int], None] | None = None) -> DemoRun:
    """Train with routeplan.train.train_loop and keep every snapshot in memory.

    The path drawn for a snapshot is recomputed from its Q-table with an RNG fixed per
    snapshot (ties are rare once Q is learned, common at the very start). The final path
    is the loop's own greedy rollout, exactly what `routeplan.train` reports.
    """
    cfg = demo_config(episodes, seed)
    setup = TrainingSetup.build(grid_map, cfg)
    events: list[dict[str, Any]] = []
    started = time.perf_counter()
    loop = train_loop(setup, emit=events.append, progress=progress)
    epsilons = {e["episode"]: e["epsilon"] for e in loop.episode_events}
    snapshots = []
    for e in events:
        if e["type"] != "snapshot":
            continue
        path = greedy_rollout(grid_map, cfg, e["q"], np.random.default_rng([seed, 2, e["episode"]]))
        snapshots.append(Snapshot(e["episode"], e["q"], path, path[-1] == grid_map.goal,
                                  epsilons.get(e["episode"])))
    return DemoRun(grid_map, cfg, setup.bfs_length, snapshots, loop.greedy,
                   round(time.perf_counter() - started, 3),
                   sum(e["steps"] for e in loop.episode_events))


# --- film strip -------------------------------------------------------------------------------------


@dataclass
class Frame:
    snapshot: Snapshot
    label: str


def film_frames(snapshots: list[Snapshot], bfs_length: int, min_frames: int = 3) -> list[Frame]:
    """Pick the snapshots that tell the story, in episode order.

    Measured on the demo mazes (step 3), the greedy path does not shrink from a long route
    to the short one: it reaches nothing until the value wave from G arrives at S, then it is
    optimal at once, and may still break a few times before it settles. The phases follow
    that story:
      lost            the first snapshot
      value spreads   two evenly spaced snapshots before the first arrival
      first arrival   / first optimal (often the same snapshot)
      long path       a longer-than-BFS path between them, if one ever shows up
      broke           the first miss after the first arrival, if any
      stable optimal  from here on every snapshot is optimal
      end             the last snapshot
    A phase that never happened is skipped; phases on the same snapshot share it. With fewer
    than `min_frames` frames, evenly spaced snapshots fill in.
    """
    if not snapshots:
        return []
    n = len(snapshots)
    optimal = [s.reached and s.length == bfs_length for s in snapshots]
    first_reach = next((i for i, s in enumerate(snapshots) if s.reached), None)
    first_opt = next((i for i, o in enumerate(optimal) if o), None)

    picks: list[tuple[int, str]] = [(0, "kayıp")]
    before = range(1, first_reach if first_reach is not None else n)
    if len(before) >= 2:
        for frac in (1 / 3, 2 / 3):
            picks.append((before[int(frac * len(before))], "değer yayılıyor"))
    if first_reach is not None:
        picks.append((first_reach, "ilk varış"))
        end = first_opt if first_opt is not None else n
        long = [i for i in range(first_reach + 1, end)
                if snapshots[i].reached and snapshots[i].length > bfs_length]
        if long:
            picks.append((long[len(long) // 2], "uzun yol"))
        broke = next((i for i in range(first_reach + 1, n) if not snapshots[i].reached), None)
        if broke is not None:
            picks.append((broke, "bozuldu"))
    if first_opt is not None:
        picks.append((first_opt, "ilk optimal"))
        stable = next((i for i in range(n) if all(optimal[i:])), None)
        if stable is not None:
            picks.append((stable, "kalıcı optimal"))
    picks.append((n - 1, "son"))

    labels: dict[int, list[str]] = {}
    for i, label in picks:
        labels.setdefault(i, [])
        if label not in labels[i]:
            labels[i].append(label)
    if len(labels) < min_frames:
        for i in np.linspace(0, len(snapshots) - 1, min_frames).round().astype(int):
            labels.setdefault(int(i), ["ara"])
    return [Frame(snapshots[i], " · ".join(labels[i])) for i in sorted(labels)]


# --- values -----------------------------------------------------------------------------------------


def _shown_cells(grid_map: GridMap) -> list[Cell]:
    """Cells that carry a value: not walls, not cliffs, not the (terminal) goal."""
    return [(r, c) for r in range(grid_map.height) for c in range(grid_map.width)
            if (r, c) not in grid_map.walls and (r, c) not in grid_map.cliffs
            and (r, c) != grid_map.goal]


def updated_mask(grid_map: GridMap, q: np.ndarray, q_init: float) -> np.ndarray:
    """(H, W) bool: True where the cell's Q-row has been updated at least once."""
    return ~np.all(np.asarray(q) == q_init, axis=1).reshape(grid_map.height, grid_map.width)


def value_norm(snapshots: list[Snapshot], grid_map: GridMap, q_init: float) -> Normalize:
    """One colour scale for every frame of a run (a per-frame scale would mislead).

    The range is that of the last snapshot, where the values have settled: dark = close to
    the goal's value, light = far from it. Earlier, lower values are clipped to the lightest
    shade. Cells never updated are excluded (their Q = q_init would look deceptively good).
    """
    if not snapshots:
        return Normalize(0.0, 1.0, clip=True)
    last = snapshots[-1]
    v = np.asarray(last.q).max(axis=1).reshape(grid_map.height, grid_map.width)
    mask = updated_mask(grid_map, last.q, q_init)
    values = [v[cell] for cell in _shown_cells(grid_map) if mask[cell]]
    if not values:
        return Normalize(0.0, 1.0, clip=True)
    vmin, vmax = float(min(values)), float(max(values))
    if vmax - vmin < 1e-12:
        vmax = vmin + 1e-12
    return Normalize(vmin, vmax, clip=True)


# --- HTML grid --------------------------------------------------------------------------------------


def cell_px(grid_map: GridMap) -> int:
    """Bigger than the dashboard (480 px): the demo is shown on a projector."""
    return max(18, min(56, 640 // max(grid_map.height, grid_map.width)))


def grid_html(grid_map: GridMap, q: np.ndarray | None = None, path: list[Cell] | None = None,
              norm: Normalize | None = None, q_init: float = 0.0, size: int | None = None) -> str:
    """The maze as an HTML grid; with `q`, cells are coloured by max-Q (fixed `norm`).

    Never-updated cells are grey with a dot, the path gets an orange outline, and hovering a
    cell shows its four Q-values.
    """
    size = size or cell_px(grid_map)
    gap = 3 if size >= 24 else 1
    ring = max(2, size // 8)
    on_path = {tuple(cell) for cell in (path or [])}
    if q is not None:
        q = np.asarray(q)
        v = q.max(axis=1).reshape(grid_map.height, grid_map.width)
        mask = updated_mask(grid_map, q, q_init)
        norm = norm or Normalize(float(np.nanmin(v)), float(np.nanmax(v)) + 1e-12, clip=True)
    cells = []
    for r in range(grid_map.height):
        for c in range(grid_map.width):
            cell = (r, c)
            bg, fg, text, title, extra = plots.CELL_FREE, plots.INK, "", f"({r},{c})", ""
            if cell in grid_map.walls:
                bg, title = plots.CELL_WALL, ""
            elif cell in grid_map.cliffs:
                bg, fg, text = plots.CELL_CLIFF, plots.CLIFF_INK, "<b>~</b>"
            elif cell != grid_map.goal and q is not None:
                row = q[r * grid_map.width + c]
                title += "  ↑{:.2f} →{:.2f} ↓{:.2f} ←{:.2f}".format(*row)
                if mask[cell]:
                    shade = float(norm(v[cell]))
                    bg = to_hex(plots.SEQ_BLUE(shade))
                    fg = "#ffffff" if shade > 0.55 else plots.INK
                else:
                    bg, text = UNVISITED, "·"
                    title += "  (hiç güncellenmedi)"
            if cell in on_path and cell not in grid_map.walls:
                extra = f"box-shadow:inset 0 0 0 {ring}px {PATH_MARK};"
            if cell == grid_map.start:
                text = "<b>S</b>"
            if cell == grid_map.goal:
                bg, fg, text = "#ffffff", plots.INK, "<b>G</b>"
                extra += f"outline:2px solid {plots.INK};outline-offset:-2px;"
            cells.append(
                f"<div title='{title}' style='display:flex;align-items:center;justify-content:center;"
                f"border-radius:3px;background:{bg};color:{fg};{extra}'>{text}</div>"
            )
    return (
        f"<div style='display:grid;grid-template-columns:repeat({grid_map.width},{size}px);"
        f"grid-auto-rows:{size}px;gap:{gap}px;font-family:sans-serif;"
        f"font-size:{max(10, size // 2)}px'>" + "".join(cells) + "</div>"
    )


def free_cells(grid_map: GridMap) -> int:
    return grid_map.n_cells - len(grid_map.walls) - len(grid_map.cliffs)
