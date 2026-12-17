"""Maze generator: recursive backtracker (DFS) plus optional loops.

    python -m routeplan.mazegen --size 15 --seed 1 [--loop-ratio 0.05] [--out-dir maps] [--force]

Cell layout for an odd size N (row, col are 0-based):
    rooms        (even, even)  always free
    inner walls  (even, odd) and (odd, even)  carved by DFS or removed for loops
    pillars      (odd, odd)  always walls
The grid edge already acts as a wall in the env, so there is no outer border.
S is the top-left room, G the bottom-right room.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from routeplan.bfs import shortest_path_length
from routeplan.maps import FREE, GOAL, START, WALL, MapError, parse_map

ROOM_STEPS = ((-2, 0), (0, 2), (2, 0), (0, -2))  # up, right, down, left


def _validate(size: int, seed: int, loop_ratio: float) -> None:
    if isinstance(size, bool) or not isinstance(size, int) or size < 3 or size % 2 == 0:
        raise ValueError(f"size must be an odd integer >= 3, got {size!r}")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError(f"seed must be an integer >= 0, got {seed!r}")
    if not 0 <= loop_ratio <= 1:
        raise ValueError(f"loop_ratio must be in [0, 1], got {loop_ratio!r}")
    if abs(loop_ratio * 100 - round(loop_ratio * 100)) > 1e-9:
        # The file name stores the ratio as a whole percentage; refuse what it cannot hold.
        raise ValueError(f"loop_ratio must have at most 2 decimals, got {loop_ratio!r}")


def generate_maze(size: int, seed: int, loop_ratio: float = 0.05) -> list[str]:
    """Return the maze as map lines (S top-left, G bottom-right). Deterministic per arguments."""
    _validate(size, seed, loop_ratio)
    rng = np.random.default_rng(seed)
    grid = [[WALL] * size for _ in range(size)]

    # 1. Perfect maze: depth-first search over rooms with an explicit stack
    #    (recursion could hit Python's depth limit on large grids).
    grid[0][0] = FREE
    visited = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        r, c = stack[-1]
        unvisited = [
            (r + dr, c + dc)
            for dr, dc in ROOM_STEPS
            if 0 <= r + dr < size and 0 <= c + dc < size and (r + dr, c + dc) not in visited
        ]
        if not unvisited:
            stack.pop()  # dead end: backtrack
            continue
        nr, nc = unvisited[int(rng.integers(len(unvisited)))]
        grid[(r + nr) // 2][(c + nc) // 2] = FREE  # knock down the wall between the rooms
        grid[nr][nc] = FREE
        visited.add((nr, nc))
        stack.append((nr, nc))

    # 2. Loops: remove a share of the inner walls that are still standing. Pillars stay.
    inner_walls = [
        (r, c)
        for r in range(size)
        for c in range(size)
        if grid[r][c] == WALL and r % 2 != c % 2
    ]
    n_remove = round(loop_ratio * len(inner_walls))
    if n_remove:
        for i in rng.choice(len(inner_walls), size=n_remove, replace=False):
            r, c = inner_walls[int(i)]
            grid[r][c] = FREE

    grid[0][0] = START
    grid[size - 1][size - 1] = GOAL
    return ["".join(row) for row in grid]


def maze_filename(size: int, seed: int, loop_ratio: float) -> str:
    return f"maze-{size}x{size}-s{seed}-l{round(loop_ratio * 100):02d}.txt"


def write_maze(
    size: int, seed: int, loop_ratio: float = 0.05, out_dir: str | Path = "maps", force: bool = False
) -> Path:
    """Generate, validate and write a maze file; refuses to overwrite unless force=True."""
    lines = generate_maze(size, seed, loop_ratio)
    path = Path(out_dir) / maze_filename(size, seed, loop_ratio)
    parse_map("\n".join(lines), name=path.stem)  # must pass the same checks as any map
    if path.exists() and not force:
        raise FileExistsError(f"{path} already exists (use --force to overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m routeplan.mazegen", description="Generate a square maze map file."
    )
    parser.add_argument("--size", type=int, required=True, help="odd size N >= 3 (N x N)")
    parser.add_argument("--seed", type=int, required=True, help="random seed (>= 0)")
    parser.add_argument("--loop-ratio", type=float, default=0.05,
                        help="share of remaining inner walls to remove, 0..1 (default 0.05)")
    parser.add_argument("--out-dir", default="maps", help="output directory (default maps)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args(argv)

    try:
        path = write_maze(args.size, args.seed, args.loop_ratio, args.out_dir, args.force)
    except (ValueError, FileExistsError, MapError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    grid_map = parse_map(path.read_text(encoding="utf-8"), name=path.stem)
    free = grid_map.n_cells - len(grid_map.walls)
    print(f"Wrote {path}")
    print(f"{grid_map.height}x{grid_map.width} | free cells {free} | "
          f"BFS shortest path {shortest_path_length(grid_map)}")
    print()
    print("\n".join(" ".join(line) for line in grid_map.to_lines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
