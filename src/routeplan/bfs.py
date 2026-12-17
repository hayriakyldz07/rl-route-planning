"""Breadth-first search: the exact shortest path, used as ground truth."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from routeplan.maps import Cell, GridMap


def shortest_path(grid_map: GridMap) -> list[Cell] | None:
    """Cells of one shortest path from start to goal (both inclusive), or None if unreachable.

    The path length in steps is len(path) - 1.
    """
    start, goal = grid_map.start, grid_map.goal
    parents: dict[Cell, Cell | None] = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        if cell == goal:
            path = []
            node: Cell | None = cell
            while node is not None:
                path.append(node)
                node = parents[node]
            return path[::-1]
        for nxt in grid_map.neighbors(cell):
            if nxt not in parents:
                parents[nxt] = cell
                queue.append(nxt)
    return None


def shortest_path_length(grid_map: GridMap) -> int | None:
    """Number of steps on a shortest start->goal path, or None if unreachable."""
    path = shortest_path(grid_map)
    return None if path is None else len(path) - 1
