import pytest

from routeplan.maps import GridMap, MapError, load_map, parse_map


# --- shipped map files ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "name, height, width, start, goal, n_walls",
    [
        ("2x2", 2, 2, (0, 0), (1, 1), 0),
        ("4x4", 4, 4, (0, 0), (2, 2), 5),
        ("8x8", 8, 8, (0, 0), (7, 7), 26),
    ],
)
def test_shipped_maps_load(project_root, name, height, width, start, goal, n_walls):
    m = load_map(project_root / "maps" / f"{name}.txt")
    assert (m.name, m.height, m.width) == (name, height, width)
    assert (m.start, m.goal) == (start, goal)
    assert len(m.walls) == n_walls


@pytest.mark.parametrize("name", ["4x4", "8x8"])
def test_shipped_maps_have_walls(project_root, name):
    assert load_map(project_root / "maps" / f"{name}.txt").walls


def test_2x2_has_no_walls_and_is_valid(project_root):
    m = load_map(project_root / "maps" / "2x2.txt")
    assert m.walls == frozenset()


# --- parsing details ------------------------------------------------------------------------


def test_round_trip_to_lines():
    text = "S.#\n..#\n#.G"
    assert parse_map(text).to_lines() == text.splitlines()


def test_tolerates_trailing_newlines_and_whitespace():
    m = parse_map("\nS. \n.G\n\n")
    assert (m.height, m.width) == (2, 2)


def test_name_is_used_in_errors():
    with pytest.raises(MapError, match=r"^mymap: "):
        parse_map("S.", name="mymap")


# --- validation errors ----------------------------------------------------------------------


def test_empty_map():
    with pytest.raises(MapError, match="empty"):
        parse_map("\n\n")


def test_unequal_rows():
    with pytest.raises(MapError, match=r"row 1 has 2 columns, expected 3"):
        parse_map("S..\n.G\n...")


def test_invalid_character_reports_position():
    with pytest.raises(MapError, match=r"invalid character 'x' at row 1, col 2"):
        parse_map("S..\n..x\n..G")


@pytest.mark.parametrize(
    "text, pattern",
    [
        (".G\n..", r"no 'S' cell found"),
        ("S.\n..", r"no 'G' cell found"),
        ("SG\nS.", r"found 2 'S' cells.*row 0, col 0; row 1, col 0"),
        ("SG\n.G", r"found 2 'G' cells.*row 0, col 1; row 1, col 1"),
    ],
)
def test_start_goal_count(text, pattern):
    with pytest.raises(MapError, match=pattern):
        parse_map(text)


def test_unreachable_goal():
    with pytest.raises(MapError, match=r"no path from S \(row 0, col 0\) to G \(row 2, col 2\)"):
        parse_map("S..\n###\n..G")


def test_goal_walled_in_diagonally_is_unreachable():
    # Only 4-neighbour moves exist; a diagonal gap is not a path.
    with pytest.raises(MapError, match="no path"):
        parse_map("S#\n#G")


# --- GridMap geometry -----------------------------------------------------------------------


@pytest.fixture
def small() -> GridMap:
    # S . #
    # . # .
    # . . G
    return parse_map("S.#\n.#.\n..G")


def test_in_bounds_and_is_free(small):
    assert small.is_free((0, 0))
    assert not small.is_free((0, 2))  # wall
    assert not small.is_free((-1, 0))  # outside behaves like a wall
    assert not small.is_free((0, 3))
    assert not small.in_bounds((3, 0))


@pytest.mark.parametrize(
    "cell, action, expected",
    [
        ((0, 0), 1, (0, 1)),  # right: free
        ((0, 0), 2, (1, 0)),  # down: free
        ((0, 0), 0, (0, 0)),  # up: off the grid -> stay
        ((0, 0), 3, (0, 0)),  # left: off the grid -> stay
        ((0, 1), 1, (0, 1)),  # right: wall -> stay
        ((0, 1), 2, (0, 1)),  # down: wall -> stay
    ],
)
def test_move(small, cell, action, expected):
    assert small.move(cell, action) == expected


def test_neighbors_in_action_order(small):
    assert list(small.neighbors((0, 0))) == [(0, 1), (1, 0)]
    assert list(small.neighbors((2, 1))) == [(2, 2), (2, 0)]
