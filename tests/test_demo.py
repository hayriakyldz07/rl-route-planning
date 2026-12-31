"""routeplan.demo: maze, in-memory training, film strip phases, colour scale, HTML grid."""

import numpy as np
import pytest

from routeplan import demo
from routeplan.maps import load_map
from routeplan.train import ConfigError, run_training


def test_make_maze_is_deterministic_and_matches_the_maze_files(project_root):
    a = demo.make_maze(15, 0.05, 1)
    assert a.to_lines() == demo.make_maze(15, 0.05, 1).to_lines()
    assert a.to_lines() != demo.make_maze(15, 0.05, 2).to_lines()
    # maze seed 1 / loop 0.05 is the very maze of configs/maze-15x15.yaml
    assert a.to_lines() == load_map(project_root / "maps" / "maze-15x15-s1-l05.txt").to_lines()


def test_every_demo_choice_has_an_episode_count():
    for size in demo.SIZES:
        for loop in demo.LOOPS.values():
            assert demo.DEMO_EPISODES[(size, loop)] >= 1


def test_demo_config_uses_the_maze_config_settings():
    cfg = demo.demo_config(800)
    assert cfg["seed"] == demo.AGENT_SEED and cfg["episodes"] == 800
    assert cfg["snapshot_every"] == 800 // demo.N_FRAMES
    assert cfg["alpha"] == 0.1 and cfg["gamma"] == 0.99 and cfg["q_init"] == 0.0
    with pytest.raises(ConfigError):
        demo.demo_config(0)


def test_in_memory_training_is_the_cli_training(project_root, tmp_path):
    """Same maze, seed and episodes as configs/maze-15x15.yaml -> the same agent."""
    cli = run_training(project_root / "configs" / "maze-15x15.yaml", tmp_path / "run")
    run = demo.train_in_memory(demo.make_maze(15, 0.05, 1), 800)
    assert np.array_equal(run.snapshots[-1].q, cli.q)
    assert run.greedy == cli.greedy_path
    assert run.optimal and run.length == cli.metrics["bfs_length"] == 60


def test_small_demo_run_is_optimal_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    run = demo.train_in_memory(demo.make_maze(9, 0.05, 1), demo.DEMO_EPISODES[(9, 0.05)],
                               progress=lambda done, total: calls.append(done))
    assert run.optimal
    assert calls[-1] == run.episodes
    assert list(tmp_path.iterdir()) == []
    # snapshots: episode 0, every snapshot_every, and the last episode, each with its own Q
    eps = [s.episode for s in run.snapshots]
    assert eps[0] == 0 and eps[-1] == run.episodes - 1 and eps == sorted(set(eps))
    assert not np.array_equal(run.snapshots[0].q, run.snapshots[-1].q)
    for s in run.snapshots:
        assert s.path[0] == run.grid_map.start and s.reached == (s.path[-1] == run.grid_map.goal)


# --- film strip -------------------------------------------------------------------------------------


def fake_snapshots(pattern: str, bfs: int = 4) -> list:
    """'.' = goal not reached, 'O' = optimal (bfs steps), 'L' = reached but longer."""
    snaps = []
    for i, ch in enumerate(pattern):
        steps = {"." : 10, "O": bfs, "L": bfs + 2}[ch]
        path = [(0, 0)] * steps + [(1, 1) if ch != "." else (0, 0)]
        snaps.append(demo.Snapshot(i * 10, np.zeros((4, 4)), path, ch != "."))
    return snaps


def labels(frames):
    return [(f.snapshot.episode, f.label) for f in frames]


def test_film_frames_tell_the_measured_story():
    # misses while the value spreads, optimal at once, breaks once, then settles
    frames = demo.film_frames(fake_snapshots(".......O.OOOOO"), bfs_length=4)
    assert labels(frames) == [
        (0, "lost"), (30, "values spreading"), (50, "values spreading"),
        (70, "first arrival · first optimal"), (80, "broke"), (90, "stays optimal"), (130, "final"),
    ]


def test_film_frames_long_path_phase_when_it_happens():
    frames = demo.film_frames(fake_snapshots("....LLLOOO"), bfs_length=4)
    assert (60, "longer path") in labels(frames)  # middle of the long run 50-60
    assert (40, "first arrival") in labels(frames) and (70, "first optimal · stays optimal") in labels(frames)


def test_film_frames_never_reached():
    frames = demo.film_frames(fake_snapshots("......"), bfs_length=4)
    assert labels(frames) == [(0, "lost"), (20, "values spreading"), (40, "values spreading"),
                              (50, "final")]


def test_film_frames_fill_in_when_the_story_is_short():
    frames = demo.film_frames(fake_snapshots("OOOOO"), bfs_length=4)
    assert labels(frames) == [(0, "lost · first arrival · first optimal · stays optimal"),
                              (20, "between"), (40, "final")]
    assert demo.film_frames([], bfs_length=4) == []


# --- values and HTML --------------------------------------------------------------------------------


def test_value_norm_ignores_never_updated_cells_walls_and_goal():
    m = demo.make_maze(9, 0.05, 1)
    state = lambda cell: cell[0] * m.width + cell[1]  # noqa: E731
    wall = next(iter(m.walls))
    other = next(cell for cell in demo._shown_cells(m) if cell != m.start)
    q = np.zeros((m.n_cells, 4))  # q_init = 0: every other row is "never updated"
    q[state(m.start)] = [-0.5, -0.2, -0.3, -0.4]  # max -0.2
    q[state(other)] = [0.7, 0.1, 0.1, 0.1]  # max 0.7
    q[state(wall)] = [-9, -9, -9, -9]  # walls never count
    q[state(m.goal)] = [5, 5, 5, 5]  # nor does the terminal goal row
    norm = demo.value_norm([demo.Snapshot(0, q, [m.start], False)], m, q_init=0.0)
    assert (norm.vmin, norm.vmax) == (pytest.approx(-0.2), pytest.approx(0.7))
    # nothing updated at all -> a harmless default scale
    blank = demo.Snapshot(0, np.zeros((m.n_cells, 4)), [m.start], False)
    assert (demo.value_norm([blank], m, 0.0).vmin, demo.value_norm([blank], m, 0.0).vmax) == (0.0, 1.0)


def test_grid_html_marks_values_path_and_unvisited_cells():
    m = demo.make_maze(9, 0.05, 1)
    run = demo.train_in_memory(m, demo.DEMO_EPISODES[(9, 0.05)])
    norm = demo.value_norm(run.snapshots, m, run.q_init)
    first = demo.grid_html(m, run.snapshots[0].q, run.snapshots[0].path, norm, run.q_init)
    last = demo.grid_html(m, run.snapshots[-1].q, run.snapshots[-1].path, norm, run.q_init)
    assert "never updated" in first  # after one episode most cells are still untouched
    assert last.count(demo.PATH_MARK) == len(set(run.snapshots[-1].path))
    assert "<b>S</b>" in last and "<b>G</b>" in last and "↑" in last
    assert demo.grid_html(m).count("<div") == m.n_cells + 1  # empty maze, no values


def test_cell_size_grows_for_the_projector():
    assert demo.cell_px(demo.make_maze(9, 0.05, 1)) == 56
    assert demo.cell_px(demo.make_maze(15, 0.05, 1)) == 42
    assert demo.cell_px(demo.make_maze(31, 0.05, 1)) == 20


# --- static figures ----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def small_run():
    return demo.train_in_memory(demo.make_maze(9, 0.05, 1), demo.DEMO_EPISODES[(9, 0.05)])


def test_path_caption_matches_the_page(small_run):
    first, last = small_run.snapshots[0], small_run.snapshots[-1]
    assert demo.path_caption(last, small_run.bfs_length) == f"ep {small_run.episodes} · 28 steps"
    assert demo.path_caption(first, small_run.bfs_length) == "ep 1 · does not reach G"


def test_draw_grid_outlines_exactly_the_path(small_run):
    from matplotlib.collections import PatchCollection

    last = small_run.snapshots[-1]
    norm = demo.value_norm(small_run.snapshots, small_run.grid_map, small_run.q_init)
    fig = demo.value_frame_figure(small_run.grid_map, last.q, last.path, norm, title="t")
    ax = fig.axes[0]
    fills, outlines = [c for c in ax.collections if isinstance(c, PatchCollection)]
    assert len(fills.get_paths()) == small_run.grid_map.n_cells
    assert len(outlines.get_paths()) == len(set(last.path))
    assert {t.get_text() for t in ax.texts} == {"S", "G"}
    # without Q: a plain map, no outlines
    fig = demo.value_frame_figure(small_run.grid_map, None, None)
    assert len([c for c in fig.axes[0].collections if isinstance(c, PatchCollection)]) == 1


def test_film_strip_figure_has_one_titled_panel_per_frame(small_run):
    frames = demo.film_frames(small_run.snapshots, small_run.bfs_length)
    norm = demo.value_norm(small_run.snapshots, small_run.grid_map, small_run.q_init)
    fig = demo.film_strip_figure(small_run, frames, norm, ncols=4)
    titled = [ax for ax in fig.axes if ax.get_title(loc="left")]
    assert len(titled) == len(frames)
    assert titled[0].get_title(loc="left").startswith(frames[0].label)
    assert len(fig.axes) % 4 == 0  # unused cells of the last row stay empty


def test_save_gif_writes_one_frame_per_snapshot(small_run, tmp_path):
    from PIL import Image

    norm = demo.value_norm(small_run.snapshots, small_run.grid_map, small_run.q_init)
    path = demo.save_gif(small_run, norm, tmp_path / "run.gif", ms=100, hold_ms=1000,
                         width_in=2.0)
    with Image.open(path) as gif:
        assert gif.n_frames == len(small_run.snapshots)
        gif.seek(gif.n_frames - 1)
        assert gif.info["duration"] == 1000
