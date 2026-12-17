from collections import deque

import pytest

from routeplan.bfs import shortest_path_length
from routeplan.maps import load_map, parse_map
from routeplan.mazegen import generate_maze, main, maze_filename


def free_cells(lines):
    return {(r, c) for r, row in enumerate(lines) for c, ch in enumerate(row) if ch != "#"}


def reachable(lines):
    """Free cells reachable from S by 4-neighbour moves."""
    free = free_cells(lines)
    seen, queue = {(0, 0)}, deque([(0, 0)])
    while queue:
        r, c = queue.popleft()
        for nxt in ((r - 1, c), (r, c + 1), (r + 1, c), (r, c - 1)):
            if nxt in free and nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def n_rooms(n):
    return ((n + 1) // 2) ** 2


def test_deterministic_per_arguments():
    assert generate_maze(15, 1) == generate_maze(15, 1)
    assert generate_maze(15, 1) != generate_maze(15, 2)
    assert generate_maze(15, 1, 0.0) != generate_maze(15, 1, 0.5)


@pytest.mark.parametrize("size", [3, 5, 15, 31])
def test_shape_start_goal_and_validity(size):
    lines = generate_maze(size, 7)
    assert len(lines) == size and all(len(row) == size for row in lines)
    assert lines[0][0] == "S" and lines[-1][-1] == "G"
    assert "".join(lines).count("S") == 1 and "".join(lines).count("G") == 1
    parse_map("\n".join(lines))  # raises MapError if anything is wrong


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("size", [5, 15, 31])
def test_perfect_maze_is_a_spanning_tree(size, seed):
    # loop_ratio = 0: every room connected, exactly rooms - 1 passages -> one path between any two cells
    lines = generate_maze(size, seed, loop_ratio=0.0)
    free = free_cells(lines)
    assert len(free) == 2 * n_rooms(size) - 1
    assert reachable(lines) == free


@pytest.mark.parametrize("ratio", [0.0, 0.25, 0.5, 1.0])
def test_rooms_free_and_pillars_kept(ratio):
    size = 15
    lines = generate_maze(size, 3, ratio)
    for r in range(size):
        for c in range(size):
            if r % 2 == 0 and c % 2 == 0:
                assert lines[r][c] != "#", (r, c)  # room
            if r % 2 == 1 and c % 2 == 1:
                assert lines[r][c] == "#", (r, c)  # pillar
    assert reachable(lines) == free_cells(lines)


def test_loop_ratio_removes_that_share_of_remaining_inner_walls():
    size = 15
    inner_total = 2 * ((size + 1) // 2) * ((size - 1) // 2)  # (even,odd) + (odd,even) cells
    remaining = inner_total - (n_rooms(size) - 1)  # walls left standing after DFS
    for ratio in (0.25, 0.5):
        added = len(free_cells(generate_maze(size, 1, ratio))) - (2 * n_rooms(size) - 1)
        assert added == round(ratio * remaining)


def test_loop_ratio_one_leaves_only_pillars():
    size = 15
    lines = generate_maze(size, 1, 1.0)
    assert len(free_cells(lines)) == size * size - ((size - 1) // 2) ** 2
    m = parse_map("\n".join(lines))
    assert shortest_path_length(m) == 2 * (size - 1)  # Manhattan distance: no detour left


def test_loops_never_lengthen_the_shortest_path():
    # Same seed -> same DFS tree; loops only remove walls from it, so a looped maze is never
    # longer than its perfect version. (0.25 vs 0.5 pick different walls: no order between them.)
    def length(r):
        return shortest_path_length(parse_map("\n".join(generate_maze(31, 2, r))))

    perfect, full = length(0.0), length(1.0)
    for r in (0.25, 0.5):
        assert full <= length(r) <= perfect


@pytest.mark.parametrize(
    "kwargs, pattern",
    [
        ({"size": 16, "seed": 1}, "odd integer"),
        ({"size": 1, "seed": 1}, "odd integer"),
        ({"size": 15.0, "seed": 1}, "odd integer"),
        ({"size": 15, "seed": -1}, "seed"),
        ({"size": 15, "seed": 1, "loop_ratio": 1.5}, r"\[0, 1\]"),
        ({"size": 15, "seed": 1, "loop_ratio": 0.125}, "2 decimals"),
    ],
)
def test_invalid_arguments(kwargs, pattern):
    with pytest.raises(ValueError, match=pattern):
        generate_maze(**kwargs)


def test_filename():
    assert maze_filename(15, 1, 0.25) == "maze-15x15-s1-l25.txt"
    assert maze_filename(31, 3, 0.0) == "maze-31x31-s3-l00.txt"
    assert maze_filename(5, 0, 1.0) == "maze-5x5-s0-l100.txt"


@pytest.mark.parametrize("size", [15, 31])
def test_shipped_maps_match_generator(project_root, size):
    m = load_map(project_root / "maps" / f"maze-{size}x{size}-s1-l05.txt")
    assert m.to_lines() == generate_maze(size, 1, 0.05)


# --- CLI ----------------------------------------------------------------------------------------


def test_cli_writes_file_and_refuses_overwrite(tmp_path, capsys):
    args = ["--size", "7", "--seed", "4", "--loop-ratio", "0.5", "--out-dir", str(tmp_path)]
    assert main(args) == 0
    path = tmp_path / "maze-7x7-s4-l50.txt"
    assert path.read_text(encoding="utf-8").splitlines() == generate_maze(7, 4, 0.5)
    assert "BFS shortest path" in capsys.readouterr().out

    path.write_text("keep me")
    assert main(args) == 2
    assert "already exists" in capsys.readouterr().err
    assert path.read_text() == "keep me"

    assert main([*args, "--force"]) == 0
    assert path.read_text(encoding="utf-8").splitlines() == generate_maze(7, 4, 0.5)


def test_cli_bad_size_exit_code(tmp_path, capsys):
    assert main(["--size", "8", "--seed", "1", "--out-dir", str(tmp_path)]) == 2
    assert "odd integer" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
