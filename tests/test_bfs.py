import itertools

import pytest

from routeplan.bfs import shortest_path, shortest_path_length
from routeplan.maps import GridMap, load_map, parse_map


def assert_valid_path(grid_map: GridMap, path: list[tuple[int, int]]) -> None:
    """A path must go S -> G through free cells, one 4-neighbour step at a time, no revisits."""
    assert path[0] == grid_map.start
    assert path[-1] == grid_map.goal
    assert all(grid_map.is_free(cell) for cell in path)
    for (r1, c1), (r2, c2) in zip(path, path[1:]):
        assert abs(r1 - r2) + abs(c1 - c2) == 1
    assert len(set(path)) == len(path)


@pytest.mark.parametrize("name, expected", [("2x2", 2), ("4x4", 4), ("8x8", 16)])
def test_shipped_map_lengths(project_root, name, expected):
    m = load_map(project_root / "maps" / f"{name}.txt")
    path = shortest_path(m)
    assert_valid_path(m, path)
    assert len(path) - 1 == expected
    assert shortest_path_length(m) == expected


def test_4x4_exact_route(project_root):
    # The short route goes right along the top; the left-hand route takes 6 steps.
    m = load_map(project_root / "maps" / "4x4.txt")
    assert shortest_path(m) == [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]


def test_open_grid_equals_manhattan_distance():
    # Without walls the shortest path length is |dr| + |dc| for every S/G pair.
    size = 4
    cells = list(itertools.product(range(size), range(size)))
    for start, goal in itertools.permutations(cells, 2):
        m = GridMap(size, size, frozenset(), start, goal)
        expected = abs(start[0] - goal[0]) + abs(start[1] - goal[1])
        assert shortest_path_length(m) == expected, (start, goal)


def test_wall_forces_detour():
    # S # G
    # . # .
    # . . .     Manhattan distance is 2, but the wall forces 6 steps.
    m = parse_map("S#G\n.#.\n...")
    path = shortest_path(m)
    assert_valid_path(m, path)
    assert len(path) - 1 == 6


def test_unreachable_returns_none():
    # Built directly: parse_map would (correctly) refuse this map.
    m = GridMap(3, 3, frozenset({(1, 0), (1, 1), (1, 2)}), start=(0, 0), goal=(2, 2))
    assert shortest_path(m) is None
    assert shortest_path_length(m) is None


def test_start_equals_goal_is_zero_steps():
    m = GridMap(2, 2, frozenset(), start=(1, 1), goal=(1, 1))
    assert shortest_path(m) == [(1, 1)]
    assert shortest_path_length(m) == 0


def test_deterministic():
    m = parse_map("S...\n....\n...G")
    assert shortest_path(m) == shortest_path(m)
