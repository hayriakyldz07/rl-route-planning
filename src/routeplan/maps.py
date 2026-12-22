"""Grid maps: ASCII parsing, validation and the immutable GridMap value object.

Map file format (one row per line):
    S  start cell (exactly one)
    G  goal cell (exactly one)
    #  wall
    .  free cell
    ~  cliff: stepping in costs rewards.cliff and sends the agent back to S (Phase 2)
Cells are addressed as (row, col), 0-based, row 0 at the top. Everything outside
the grid behaves like a wall.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from routeplan.bfs import shortest_path

Cell = tuple[int, int]

# Action index -> (d_row, d_col). Shared by BFS and the env: 0=up, 1=right, 2=down, 3=left.
ACTION_DELTAS: tuple[Cell, ...] = ((-1, 0), (0, 1), (1, 0), (0, -1))

START, GOAL, WALL, FREE, CLIFF = "S", "G", "#", ".", "~"
VALID_CHARS = frozenset(START + GOAL + WALL + FREE + CLIFF)


class MapError(ValueError):
    """Raised when a map is malformed or has no path from S to G."""


@dataclass(frozen=True)
class GridMap:
    height: int
    width: int
    walls: frozenset[Cell]
    start: Cell
    goal: Cell
    name: str = "map"
    cliffs: frozenset[Cell] = frozenset()

    @property
    def n_cells(self) -> int:
        return self.height * self.width

    def in_bounds(self, cell: Cell) -> bool:
        r, c = cell
        return 0 <= r < self.height and 0 <= c < self.width

    def is_free(self, cell: Cell) -> bool:
        """True if a move into `cell` is not blocked (inside the grid and not a wall).

        A cliff is not blocked: the agent can step into it (and is sent back to S by the env).
        """
        return self.in_bounds(cell) and cell not in self.walls

    def move(self, cell: Cell, action: int) -> Cell:
        """Deterministic move: the target cell (possibly a cliff), or `cell` itself if blocked.

        The env, not this method, handles what happens on a cliff.
        """
        dr, dc = ACTION_DELTAS[action]
        target = (cell[0] + dr, cell[1] + dc)
        return target if self.is_free(target) else cell

    def neighbors(self, cell: Cell) -> Iterator[Cell]:
        """Cells reachable in one safe step, in action order (up, right, down, left).

        Cliffs are excluded: a path through a cliff never arrives anywhere, so BFS and the
        S->G path check must treat them as impassable.
        """
        for action in range(len(ACTION_DELTAS)):
            target = self.move(cell, action)
            if target != cell and target not in self.cliffs:
                yield target

    def to_lines(self) -> list[str]:
        """Render back to the ASCII format (round-trips with parse_map)."""
        lines = []
        for r in range(self.height):
            row = []
            for c in range(self.width):
                cell = (r, c)
                if cell == self.start:
                    row.append(START)
                elif cell == self.goal:
                    row.append(GOAL)
                elif cell in self.walls:
                    row.append(WALL)
                elif cell in self.cliffs:
                    row.append(CLIFF)
                else:
                    row.append(FREE)
            lines.append("".join(row))
        return lines


def _fmt(cell: Cell) -> str:
    return f"row {cell[0]}, col {cell[1]}"


def _exactly_one(cells: list[Cell], char: str, name: str) -> Cell:
    if not cells:
        raise MapError(f"{name}: no '{char}' cell found; expected exactly 1")
    if len(cells) > 1:
        where = "; ".join(_fmt(c) for c in cells)
        raise MapError(f"{name}: found {len(cells)} '{char}' cells, expected exactly 1: {where}")
    return cells[0]


def parse_map(text: str, name: str = "map") -> GridMap:
    """Parse and validate an ASCII map. Raises MapError with row/col on any problem.

    Trailing whitespace on each line and blank lines at the start/end are ignored.
    """
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        raise MapError(f"{name}: map is empty")

    width = len(lines[0])
    starts: list[Cell] = []
    goals: list[Cell] = []
    walls: set[Cell] = set()
    cliffs: set[Cell] = set()
    for r, line in enumerate(lines):
        if len(line) != width:
            raise MapError(
                f"{name}: row {r} has {len(line)} columns, expected {width} (same as row 0)"
            )
        for c, ch in enumerate(line):
            if ch not in VALID_CHARS:
                raise MapError(
                    f"{name}: invalid character {ch!r} at {_fmt((r, c))}; allowed: S G # . ~"
                )
            if ch == START:
                starts.append((r, c))
            elif ch == GOAL:
                goals.append((r, c))
            elif ch == WALL:
                walls.add((r, c))
            elif ch == CLIFF:
                cliffs.add((r, c))

    grid_map = GridMap(
        height=len(lines),
        width=width,
        walls=frozenset(walls),
        start=_exactly_one(starts, START, name),
        goal=_exactly_one(goals, GOAL, name),
        name=name,
        cliffs=frozenset(cliffs),
    )
    if shortest_path(grid_map) is None:
        raise MapError(
            f"{name}: no path from S ({_fmt(grid_map.start)}) to G ({_fmt(grid_map.goal)})"
            + (" that avoids the cliffs" if cliffs else "")
        )
    return grid_map


def load_map(path: str | Path) -> GridMap:
    """Load and validate a map file. The map name is the file stem (e.g. '4x4')."""
    path = Path(path)
    return parse_map(path.read_text(encoding="utf-8"), name=path.stem)
