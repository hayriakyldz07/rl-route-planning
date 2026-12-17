import numpy as np
import pytest
from matplotlib.figure import Figure

from routeplan.maps import load_map
from routeplan.plots import (
    PLOT_FILES,
    default_window,
    learning_curve,
    max_q_grid,
    moving_average,
    policy_arrows,
    q_heatmap,
    write_run_plots,
)

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def map4(project_root):
    return load_map(project_root / "maps" / "4x4.txt")


def fake_episodes(n):
    return [
        {"episode": i, "return": -1 + i / n, "steps": n - i, "epsilon": 1 - i / n, "success": True}
        for i in range(n)
    ]


def test_moving_average_is_trailing_and_handles_warmup():
    assert np.allclose(moving_average([1, 2, 3, 4, 5], 2), [1, 1.5, 2.5, 3.5, 4.5])
    assert np.allclose(moving_average([2, 4, 6], 10), [2, 3, 4])  # window > length
    assert moving_average([], 5).size == 0


def test_default_window():
    assert default_window(100) == 5
    assert default_window(10000) == 200


def test_max_q_grid_masks_walls_and_goal(map4):
    q = np.arange(16 * 4, dtype=float).reshape(16, 4)
    v = max_q_grid(map4, q)
    assert v.shape == (4, 4)
    assert np.isnan(v[map4.goal])
    assert all(np.isnan(v[r, c]) for r, c in map4.walls)
    assert v[0, 0] == 3  # max of row 0 = [0, 1, 2, 3]


def test_figures_build_on_untrained_q(map4):
    # All-zero Q: every arrow is '?', heatmap range is degenerate; must not crash.
    q = np.zeros((16, 4))
    assert isinstance(policy_arrows(map4, q, path=[map4.start]), Figure)
    assert isinstance(q_heatmap(map4, q), Figure)
    assert isinstance(learning_curve([]), Figure)


def test_learning_curve_has_three_panels():
    fig = learning_curve(fake_episodes(50), bfs_length=4)
    assert len(fig.axes) == 3


def test_write_run_plots_writes_pngs(tmp_path, map4):
    q = np.random.default_rng(0).normal(size=(16, 4))
    paths = write_run_plots(tmp_path, map4, q, fake_episodes(30), [map4.start], 4)
    assert [p.name for p in paths] == list(PLOT_FILES)
    for p in paths:
        assert p.read_bytes()[:8] == PNG_MAGIC


def test_policy_arrows_marks_q_init_rows_as_unvisited(map4):
    q = np.full((16, 4), 1.0)
    fig = policy_arrows(map4, q, q_init=1.0)
    question_marks = [t for t in fig.axes[0].texts if t.get_text() == "?"]
    n_free = 16 - len(map4.walls) - 1  # minus the goal
    assert len(question_marks) == n_free
