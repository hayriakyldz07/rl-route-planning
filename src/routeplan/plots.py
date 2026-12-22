"""Static figures for a run: learning curve, policy arrows, max-Q heatmap.

Every builder returns a matplotlib Figure (no pyplot, no global state), so the same
functions serve train.py (saved as PNG) and the dashboard (rendered in the page).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.collections import PatchCollection
from matplotlib.patches import Rectangle

from routeplan.maps import ACTION_DELTAS, Cell, GridMap

# --- style ---------------------------------------------------------------------------------------
INK = "#191919"  # primary text
INK_2 = "#666666"  # axis ticks, titles, secondary labels
GRIDLINE = "#e7e7e7"
AXIS_LINE = "#c2c2c2"
SERIES = "#257de0"  # the one data series
SERIES_FAINT = "#b6d5f8"  # raw per-episode values behind the moving average
CELL_FREE = "#f1f1f1"
CELL_PATH = "#cce3fd"
CELL_WALL = "#474747"
CELL_CLIFF = "#f9c9ca"  # light red: danger, distinct from the blue data ramp
CLIFF_INK = "#a3262a"  # the '~' mark on a cliff cell
SURFACE = "#ffffff"
# Sequential one-hue ramp (light = low, dark = high) for magnitudes.
SEQ_BLUE = LinearSegmentedColormap.from_list(
    "seq_blue", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
)
CELL_GAP = 0.06  # surface gap between grid cells, in cell units
DPI = 150

PLOT_FILES = ("learning_curve.png", "policy.png", "q_heatmap.png")


def _new_figure(width: float, height: float) -> Figure:
    return Figure(figsize=(width, height), dpi=DPI, facecolor=SURFACE, layout="constrained")


def _style_axes(ax: Any) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS_LINE)
    ax.tick_params(colors=INK_2, labelsize=8, length=0, pad=4)
    ax.grid(axis="y", color=GRIDLINE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.label.set_color(INK_2)
    ax.xaxis.label.set_color(INK_2)


def moving_average(values: Sequence[float], window: int) -> np.ndarray:
    """Trailing mean; the first window-1 points average over what exists so far."""
    x = np.asarray(values, dtype=np.float64)
    if x.size == 0:
        return x
    window = max(1, min(int(window), x.size))
    csum = np.concatenate(([0.0], np.cumsum(x)))
    idx = np.arange(x.size)
    lo = np.maximum(0, idx - window + 1)
    return (csum[idx + 1] - csum[lo]) / (idx + 1 - lo)


def default_window(n_episodes: int) -> int:
    """About 2% of the run, at least 5 episodes: smooth enough, still responsive."""
    return max(5, n_episodes // 50)


# --- learning curve ------------------------------------------------------------------------------


def learning_curve(
    episodes: Sequence[Mapping[str, Any]],
    bfs_length: int | None = None,
    window: int | None = None,
    title: str | None = None,
    show_falls: bool = False,
) -> Figure:
    """Stacked panels sharing the episode axis: return, steps, (falls,) epsilon.

    `episodes` are the "episode" events (episode, return, steps, epsilon, ...).
    `show_falls` adds a cliff-falls panel (maps with '~'; old events count as 0 falls).
    Each measure gets its own y-axis (they have unrelated scales); raw values are
    drawn faint, their moving average solid.
    """
    ep = np.array([e["episode"] for e in episodes], dtype=np.int64)
    returns = [e["return"] for e in episodes]
    steps = [e["steps"] for e in episodes]
    eps = [e["epsilon"] for e in episodes]
    window = window or default_window(len(episodes))

    names = [("Return", returns, True), ("Steps", steps, True)]
    if show_falls:
        names.append(("Cliff falls", [e.get("falls", 0) for e in episodes], True))
    names.append(("Epsilon (ε)", eps, False))
    fig = _new_figure(7.0, 2.07 * len(names))
    axes = fig.subplots(len(names), 1, sharex=True)
    panels = [(ax, values, label, smooth) for ax, (label, values, smooth) in zip(axes, names)]
    for ax, values, label, smooth in panels:
        _style_axes(ax)
        ax.set_ylabel(label)
        if len(ep) == 0:
            continue
        if smooth:
            ax.plot(ep, values, color=SERIES_FAINT, linewidth=0.8)
            ax.plot(ep, moving_average(values, window), color=SERIES, linewidth=2)
        else:
            ax.plot(ep, values, color=SERIES, linewidth=2)

    if bfs_length is not None and len(ep):
        axes[1].axhline(bfs_length, color=INK_2, linewidth=1)
        axes[1].annotate(
            f"BFS shortest = {bfs_length}",
            xy=(1, bfs_length), xycoords=("axes fraction", "data"),
            xytext=(-4, 4), textcoords="offset points",
            ha="right", va="bottom", color=INK_2, fontsize=8,
        )
    axes[-1].set_ylim(0, 1.05)
    axes[-1].set_xlabel("Episode")
    axes[0].set_title(
        (f"{title}  ·  " if title else "")
        + f"faint: per episode, solid: moving average ({window} ep.)",
        loc="left", color=INK_2, fontsize=8,
    )
    return fig


# --- grid figures ---------------------------------------------------------------------------------


def _grid_figure(grid_map: GridMap, extra_width: float = 0.0) -> tuple[Figure, Any]:
    cell_in = 0.62 if max(grid_map.height, grid_map.width) > 4 else 0.9
    fig = _new_figure(
        max(3.2, grid_map.width * cell_in + 0.4 + extra_width),
        max(3.2, grid_map.height * cell_in + 0.7),
    )
    ax = fig.add_subplot()
    ax.set_xlim(-0.5, grid_map.width - 0.5)
    ax.set_ylim(grid_map.height - 0.5, -0.5)  # row 0 at the top
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def _draw_cells(ax: Any, cells: list[tuple[Cell, Any]]) -> None:
    """Draw all cell squares as one collection (961 separate patches are slow on 31x31)."""
    size = 1 - CELL_GAP
    squares = [Rectangle((c - size / 2, r - size / 2), size, size) for (r, c), _ in cells]
    ax.add_collection(PatchCollection(squares, facecolors=[color for _, color in cells],
                                      edgecolors="none"))


def _label(ax: Any, cell: Cell, text: str, corner: bool = False, color: str = INK) -> None:
    r, c = cell
    if corner:  # small tag in the top-left corner, leaving the centre for an arrow/value
        ax.text(c - 0.4, r - 0.4, text, ha="left", va="top", fontsize=7,
                fontweight="bold", color=color)
    else:
        ax.text(c, r, text, ha="center", va="center", fontsize=11, fontweight="bold", color=color)


def policy_arrows(
    grid_map: GridMap,
    q: np.ndarray,
    path: Sequence[Cell] | None = None,
    title: str | None = None,
    q_init: float = 0.0,
) -> Figure:
    """Greedy action per free cell as an arrow; the greedy path's cells are shaded.

    Cells whose Q-row still equals q_init everywhere (never updated) show '?' instead.
    """
    path_cells = {tuple(p) for p in (path or [])}
    fig, ax = _grid_figure(grid_map)
    cells: list[tuple[Cell, Any]] = []
    xs, ys, us, vs, colors = [], [], [], [], []
    for r in range(grid_map.height):
        for c in range(grid_map.width):
            cell = (r, c)
            if cell in grid_map.walls:
                cells.append((cell, CELL_WALL))
                continue
            if cell in grid_map.cliffs:
                cells.append((cell, CELL_CLIFF))
                _label(ax, cell, "~", color=CLIFF_INK)
                continue
            on_path = cell in path_cells
            cells.append((cell, CELL_PATH if on_path else CELL_FREE))
            if cell == grid_map.goal:
                _label(ax, cell, "G")
                continue
            if cell == grid_map.start:
                _label(ax, cell, "S", corner=True)
            row = q[r * grid_map.width + c]
            if np.all(row == q_init):
                ax.text(c, r, "?", ha="center", va="center", fontsize=9, color=INK_2)
                continue
            dr, dc = ACTION_DELTAS[int(np.argmax(row))]
            xs.append(c)
            ys.append(r)
            us.append(dc * 0.5)
            vs.append(dr * 0.5)
            colors.append(INK if on_path else INK_2)
    _draw_cells(ax, cells)
    if xs:
        ax.quiver(
            xs, ys, us, vs, color=colors, angles="xy", scale_units="xy", scale=1,
            pivot="middle", width=0.012 if grid_map.width > 4 else 0.016,
            headwidth=4, headlength=4, headaxislength=3.5,
        )
    if title:
        ax.set_title(title, loc="left", color=INK_2, fontsize=9)
    return fig


def max_q_grid(grid_map: GridMap, q: np.ndarray) -> np.ndarray:
    """max_a Q[s,a] reshaped to (H, W); walls, cliffs and the goal are NaN (no value to show).

    The agent never stands on a cliff (it is sent back to S), so a cliff's Q-row is never used.
    """
    v = q.max(axis=1).reshape(grid_map.height, grid_map.width).astype(np.float64)
    for r, c in grid_map.walls | grid_map.cliffs:
        v[r, c] = np.nan
    v[grid_map.goal] = np.nan  # terminal: never updated, its value is 0 by definition
    return v


def q_heatmap(
    grid_map: GridMap, q: np.ndarray, title: str | None = None, annotate: bool = True
) -> Figure:
    """max-Q per cell on a one-hue sequential ramp (darker = higher), values written in."""
    v = max_q_grid(grid_map, q)
    finite = v[np.isfinite(v)]
    vmin, vmax = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    if vmax - vmin < 1e-12:
        vmax = vmin + 1e-12
    norm = Normalize(vmin=vmin, vmax=vmax)

    fig, ax = _grid_figure(grid_map, extra_width=0.9)
    cells: list[tuple[Cell, Any]] = []
    for r in range(grid_map.height):
        for c in range(grid_map.width):
            cell = (r, c)
            if cell in grid_map.walls:
                cells.append((cell, CELL_WALL))
            elif cell in grid_map.cliffs:
                cells.append((cell, CELL_CLIFF))
                _label(ax, cell, "~", color=CLIFF_INK)
            elif cell == grid_map.goal:
                cells.append((cell, CELL_FREE))
                _label(ax, cell, "G")
            else:
                shade = float(norm(v[r, c]))
                ink = SURFACE if shade > 0.55 else INK
                cells.append((cell, SEQ_BLUE(shade)))
                if annotate:
                    ax.text(c, r, f"{v[r, c]:.2f}", ha="center", va="center",
                            fontsize=7 if grid_map.width > 4 else 9, color=ink)
                if cell == grid_map.start:
                    _label(ax, cell, "S", corner=True, color=ink)
    _draw_cells(ax, cells)
    cbar = fig.colorbar(ScalarMappable(norm=norm, cmap=SEQ_BLUE), ax=ax, shrink=0.8)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=INK_2, labelsize=8, length=0)
    cbar.set_label("max Q(s, a)", color=INK_2)
    if title:
        ax.set_title(title, loc="left", color=INK_2, fontsize=9)
    return fig


# --- run outputs ----------------------------------------------------------------------------------


def save_figure(fig: Figure, path: str | Path) -> Path:
    path = Path(path)
    fig.savefig(path, dpi=DPI, facecolor=SURFACE)
    return path


def write_run_plots(
    run_dir: str | Path,
    grid_map: GridMap,
    q: np.ndarray,
    episodes: Sequence[Mapping[str, Any]],
    greedy_path: Sequence[Cell],
    bfs_length: int | None,
    q_init: float = 0.0,
) -> list[Path]:
    """Write learning_curve.png, policy.png and q_heatmap.png into run_dir."""
    run_dir = Path(run_dir)
    reached = bool(greedy_path) and tuple(greedy_path[-1]) == grid_map.goal
    steps = len(greedy_path) - 1
    verdict = "optimal" if reached and steps == bfs_length else "NOT optimal"
    greedy = f"{steps} steps" if reached else f"goal not reached in {steps} steps"
    policy_title = f"{grid_map.name}  ·  greedy: {greedy}, BFS: {bfs_length}  ·  {verdict}"
    return [
        save_figure(learning_curve(episodes, bfs_length, title=grid_map.name,
                                   show_falls=bool(grid_map.cliffs)),
                    run_dir / PLOT_FILES[0]),
        save_figure(policy_arrows(grid_map, q, greedy_path, title=policy_title, q_init=q_init),
                    run_dir / PLOT_FILES[1]),
        save_figure(q_heatmap(grid_map, q, title=f"{grid_map.name}  ·  max-Q per cell"),
                    run_dir / PLOT_FILES[2]),
    ]
