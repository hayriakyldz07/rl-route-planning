"""Building blocks of the live demo page (Phase 3, ADR 0018). No Streamlit here.

The page generates a maze in memory, trains on it in memory with the same loop as the CLI
(train_loop) and tells the story of one run: how the max-Q values spread out from G and
how the greedy path gets shorter. Nothing is written to disk.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import PatchCollection
from matplotlib.colors import Normalize, to_hex
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from routeplan import plots
from routeplan.agent import QLearningAgent
from routeplan.env import GridWorldEnv
from routeplan.maps import Cell, GridMap, parse_map
from routeplan.mazegen import generate_maze
from routeplan.train import TrainingSetup, normalize_config, train_loop

SIZES = (9, 15, 31)
LOOPS = {"Single path": 0.0, "Few loops": 0.05, "Many loops": 0.25}
# Episodes per (size, loop_ratio): the smallest candidate that is 20/20 optimal (5 mazes x
# 4 agent seeds) with the next candidate 20/20 as well, plus one step of margin.
# Measured by docs/experiments/scripts/demo_episodes.py, see
# docs/experiments/2026-12-22-demo-episodes.md. Seconds = one run alone on maze seed 1.
DEMO_EPISODES: dict[tuple[int, float], int] = {
    (9, 0.0): 400, (9, 0.05): 300, (9, 0.25): 300,        # ~0.2 s
    (15, 0.0): 800, (15, 0.05): 800, (15, 0.25): 600,     # ~1 s
    (31, 0.0): 4000, (31, 0.05): 2000, (31, 0.25): 2000,  # 7.4 / 5.1 / 4.0 s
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
    def outcome(self) -> str:
        """'optimal'; 'longer' (reaches G on a longer route: two almost equal routes, more
        episodes do not help); 'loop' (never reaches G: the budget was too small)."""
        if self.optimal:
            return "optimal"
        return "longer" if self.reached else "loop"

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

    picks: list[tuple[int, str]] = [(0, "lost")]
    before = range(1, first_reach if first_reach is not None else n)
    if len(before) >= 2:
        for frac in (1 / 3, 2 / 3):
            picks.append((before[int(frac * len(before))], "values spreading"))
    if first_reach is not None:
        picks.append((first_reach, "first arrival"))
        end = first_opt if first_opt is not None else n
        long = [i for i in range(first_reach + 1, end)
                if snapshots[i].reached and snapshots[i].length > bfs_length]
        if long:
            picks.append((long[len(long) // 2], "longer path"))
        broke = next((i for i in range(first_reach + 1, n) if not snapshots[i].reached), None)
        if broke is not None:
            picks.append((broke, "broke"))
    if first_opt is not None:
        picks.append((first_opt, "first optimal"))
        stable = next((i for i in range(n) if all(optimal[i:])), None)
        if stable is not None:
            picks.append((stable, "stays optimal"))
    picks.append((n - 1, "final"))

    labels: dict[int, list[str]] = {}
    for i, label in picks:
        labels.setdefault(i, [])
        if label not in labels[i]:
            labels[i].append(label)
    if len(labels) < min_frames:
        for i in np.linspace(0, len(snapshots) - 1, min_frames).round().astype(int):
            labels.setdefault(int(i), ["between"])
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
              norm: Normalize | None = None, q_init: float = 0.0, size: int | None = None,
              max_height: str | None = None) -> str:
    """The maze as an HTML grid; with `q`, cells are coloured by max-Q (fixed `norm`).

    Never-updated cells are grey with a dot, the path gets an orange outline, and hovering a
    cell shows its four Q-values. `size` is the cell size in px (default: cell_px). With
    `max_height` (a CSS length, e.g. "calc(100vh - 480px)") cells shrink so that the whole
    grid fits in that height: on a 720p projector the goal row must still be on screen.
    """
    size = size or cell_px(grid_map)
    gap = 3 if size >= 24 else 1
    ring = max(2, size // 8)
    n = max(grid_map.height, grid_map.width)
    cell_css = f"{size}px"
    if max_height:
        cell_css = f"min({size}px, max(10px, calc(({max_height} - {gap * (n - 1)}px) / {n})))"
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
                    title += "  (never updated)"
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
        f"<div style='--cell:{cell_css};display:grid;"
        f"grid-template-columns:repeat({grid_map.width},var(--cell));"
        f"grid-auto-rows:var(--cell);gap:{gap}px;font-family:sans-serif;"
        f"font-size:max(9px, calc(var(--cell) / 2))'>" + "".join(cells) + "</div>"
    )


def free_cells(grid_map: GridMap) -> int:
    return grid_map.n_cells - len(grid_map.walls) - len(grid_map.cliffs)


# --- static figures (slides, docs/sunum/export_figures.py) -----------------------------------------


def path_caption(snapshot: Snapshot, bfs_length: int) -> str:
    """'ep 361 · 60 steps' or 'ep 41 · does not reach G': the same numbers as the page."""
    reach = f"{snapshot.length} steps" if snapshot.reached else "does not reach G"
    return f"ep {snapshot.episode + 1:,} · {reach}"


def draw_grid(ax: Any, grid_map: GridMap, q: np.ndarray | None = None,
              path: list[Cell] | None = None, norm: Normalize | None = None,
              q_init: float = 0.0, fontsize: float = 10) -> None:
    """The grid_html picture drawn on a matplotlib axes (same colours and rules).

    With `q`: cells coloured by max-Q on the fixed `norm`, never-updated cells grey. Without:
    plain free cells (a map or a path only). The path gets an orange outline.
    """
    h, w = grid_map.height, grid_map.width
    n = max(h, w)
    ax.set_xlim(-0.5, w - 0.5)
    ax.set_ylim(h - 0.5, -0.5)  # row 0 at the top
    ax.set_aspect("equal")
    ax.axis("off")
    if q is not None:
        q = np.asarray(q)
        v = q.max(axis=1).reshape(h, w)
        mask = updated_mask(grid_map, q, q_init)
        if norm is None:
            norm = Normalize(float(v.min()), float(v.max()) + 1e-12, clip=True)
    label_size = fontsize if n <= 15 else fontsize * 0.6
    cells = []
    for r in range(h):
        for c in range(w):
            cell = (r, c)
            ink = plots.INK
            if cell in grid_map.walls:
                cells.append((cell, plots.CELL_WALL))
                continue
            if cell in grid_map.cliffs:
                cells.append((cell, plots.CELL_CLIFF))
                ax.text(c, r, "~", ha="center", va="center", fontsize=label_size,
                        fontweight="bold", color=plots.CLIFF_INK)
                continue
            if cell == grid_map.goal:
                cells.append((cell, plots.SURFACE))
            elif q is not None and mask[cell]:
                shade = float(norm(v[cell]))
                cells.append((cell, plots.SEQ_BLUE(shade)))
                ink = plots.SURFACE if shade > 0.55 else plots.INK
            elif q is not None:
                cells.append((cell, UNVISITED))
            else:
                cells.append((cell, plots.CELL_FREE))
            if cell in (grid_map.start, grid_map.goal):
                ax.text(c, r, "S" if cell == grid_map.start else "G", ha="center",
                        va="center", fontsize=label_size, fontweight="bold", color=ink)
    plots._draw_cells(ax, cells)

    size = 1 - plots.CELL_GAP
    inset = 0.1  # the outline sits inside the cell, like the page's inset box-shadow
    lw = max(0.8, min(2.5, 40 / n))
    walls = grid_map.walls
    outlines = [Rectangle((c - size / 2 + inset, r - size / 2 + inset),
                          size - 2 * inset, size - 2 * inset)
                for r, c in {tuple(p) for p in (path or [])} if (r, c) not in walls]
    if outlines:
        ax.add_collection(PatchCollection(outlines, facecolors="none", edgecolors=PATH_MARK,
                                          linewidths=lw))
    gr, gc = grid_map.goal
    ax.add_patch(Rectangle((gc - size / 2, gr - size / 2), size, size, fill=False,
                           edgecolor=plots.INK, linewidth=lw * 0.8))


def value_frame_figure(grid_map: GridMap, q: np.ndarray | None, path: list[Cell] | None,
                       norm: Normalize | None = None, q_init: float = 0.0,
                       title: str | None = None, width_in: float = 5.0,
                       fontsize: float = 11) -> Figure:
    """One frame of the demo: max-Q colours + greedy path, as a figure."""
    ratio = grid_map.height / grid_map.width
    fig = plots._new_figure(width_in, width_in * ratio + (0.45 if title else 0.1))
    ax = fig.add_subplot()
    draw_grid(ax, grid_map, q, path, norm, q_init, fontsize)
    if title:
        ax.set_title(title, loc="left", color=plots.INK_2, fontsize=fontsize)
    return fig


def film_strip_figure(run: DemoRun, frames: list[Frame], norm: Normalize, ncols: int = 4,
                      panel_in: float = 2.8, fontsize: float = 11) -> Figure:
    """The page's film strip as one figure: phase label and 'ep N · X steps' over each frame."""
    rows = -(-len(frames) // ncols)
    fig = plots._new_figure(ncols * panel_in, rows * (panel_in + 0.6))
    axes = fig.subplots(rows, ncols, squeeze=False).ravel()
    for ax, frame in zip(axes, frames):
        snap = frame.snapshot
        draw_grid(ax, run.grid_map, snap.q, snap.path, norm, run.q_init, fontsize)
        ax.set_title(f"{frame.label}\n{path_caption(snap, run.bfs_length)}", loc="left",
                     color=plots.INK, fontsize=fontsize, linespacing=1.4)
    for ax in axes[len(frames):]:
        ax.axis("off")
    return fig


def figure_image(fig: Figure) -> Any:
    """Render a figure to a PIL image (RGB)."""
    from PIL import Image

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    return Image.fromarray(np.asarray(canvas.buffer_rgba())).convert("RGB")


def save_gif(run: DemoRun, norm: Normalize, path: str | Path, ms: int = 250,
             hold_ms: int = 2500, width_in: float = 5.0) -> Path:
    """Every snapshot of the run as one GIF frame; the last frame is held for `hold_ms`."""
    images = []
    for snap in run.snapshots:
        eps = f" · ε = {snap.epsilon:.2f}" if snap.epsilon is not None else ""
        fig = value_frame_figure(run.grid_map, snap.q, snap.path, norm, run.q_init,
                                 title=f"{path_caption(snap, run.bfs_length)}{eps}",
                                 width_in=width_in)
        images.append(figure_image(fig))
    if not images:
        raise ValueError("the run has no snapshots")
    path = Path(path)
    durations = [ms] * (len(images) - 1) + [hold_ms]
    images[0].save(path, save_all=True, append_images=images[1:], duration=durations,
                   loop=0, optimize=True)
    return path
