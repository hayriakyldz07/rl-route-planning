"""Cliff cells ('~'): map parsing, BFS, env dynamics, rendering and the shipped cliff configs."""

import numpy as np
import pytest

from routeplan.agent import QLearningAgent, run_episode
from routeplan.bfs import shortest_path, shortest_path_length
from routeplan.env import GridWorldEnv, Rewards
from routeplan.maps import MapError, load_map, parse_map
from routeplan.plots import learning_curve, max_q_grid, policy_arrows, q_heatmap
from routeplan.train import policy_ascii, run_training

UP, RIGHT, DOWN, LEFT = range(4)


@pytest.fixture
def cliff(project_root):
    # . . . . . . . . . . . .
    # . . . . . . . . . . . .
    # . . . . . . . . . . . .
    # S ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ G
    return load_map(project_root / "maps" / "cliff-4x12.txt")


# --- map and BFS ----------------------------------------------------------------------------


def test_parse_cliffs(cliff):
    assert cliff.cliffs == frozenset((3, c) for c in range(1, 11))
    assert not cliff.walls
    assert (cliff.start, cliff.goal) == ((3, 0), (3, 11))


def test_to_lines_round_trip(cliff):
    assert cliff.to_lines()[3] == "S~~~~~~~~~~G"
    assert parse_map("\n".join(cliff.to_lines()), name=cliff.name) == cliff


def test_maps_without_cliffs_have_none(project_root):
    assert load_map(project_root / "maps" / "4x4.txt").cliffs == frozenset()


def test_move_enters_cliff_but_neighbors_skip_it(cliff):
    assert cliff.move((3, 0), RIGHT) == (3, 1)  # physically possible: the env handles the fall
    assert list(cliff.neighbors((3, 0))) == [(2, 0)]  # but never a step on a path


def test_bfs_goes_around_the_cliff(cliff):
    path = shortest_path(cliff)
    assert shortest_path_length(cliff) == 13  # up, 11 x right, down (straight would be 11)
    assert not set(path) & cliff.cliffs


def test_map_whose_only_path_crosses_a_cliff_is_rejected():
    with pytest.raises(MapError, match="no path .* avoids the cliffs"):
        parse_map("S~G")


def test_invalid_character_message_lists_cliff():
    with pytest.raises(MapError, match=r"allowed: S G # \. ~"):
        parse_map("S?G")


# --- env ------------------------------------------------------------------------------------


@pytest.fixture
def env(cliff):
    env = GridWorldEnv(cliff)
    env.reset(seed=0)
    return env


def test_falling_sends_back_to_start(env, cliff):
    env.step(UP)  # (2,0)
    env.step(RIGHT)  # (2,1), right above a cliff
    obs, reward, terminated, truncated, info = env.step(DOWN)
    assert reward == -1.0
    assert info["fell"] is True and info["hit_wall"] is False
    assert info["cell"] == cliff.start and obs == env.cell_to_state(cliff.start)
    assert not terminated and not truncated  # the episode goes on
    assert env.elapsed_steps == 3  # the fall counts as a step


def test_normal_steps_do_not_fall(env):
    _, reward, _, _, info = env.step(UP)
    assert info["fell"] is False and reward == -0.01


def test_cliff_reward_is_configurable(cliff):
    env = GridWorldEnv(cliff, rewards={"cliff": -5.0})
    env.reset()
    assert env.step(RIGHT)[1] == -5.0
    assert Rewards.from_mapping({"cliff": -2}).cliff == -2.0
    assert Rewards().cliff == -1.0


def test_falls_count_toward_truncation(cliff):
    env = GridWorldEnv(cliff, max_steps_factor=1)  # 48 steps
    env.reset()
    for _ in range(47):
        assert not env.step(RIGHT)[3]  # S -> cliff -> S ...
    _, _, terminated, truncated, info = env.step(RIGHT)
    assert info["fell"] and truncated and not terminated


def test_run_episode_counts_falls(cliff):
    env = GridWorldEnv(cliff, max_steps_factor=1)
    agent = QLearningAgent(env.observation_space.n, seed=0)
    agent.q[env.cell_to_state(cliff.start), RIGHT] = 1.0  # greedy: walk into the cliff forever
    result = run_episode(env, agent, epsilon=0.0, learn=False)
    assert result.falls == 48 and not result.success
    assert set(result.trajectory) == {cliff.start}


# --- rendering ------------------------------------------------------------------------------


def test_policy_ascii_marks_cliffs(cliff):
    lines = policy_ascii(cliff, np.zeros((48, 4))).splitlines()
    assert lines[3].split() == ["?", *"~" * 10, "G"]  # S never updated: "?"


def test_plots_draw_cliff_maps(cliff):
    q = np.random.default_rng(0).normal(size=(48, 4))
    v = max_q_grid(cliff, q)
    assert np.isnan(v[3, 1:11]).all() and np.isfinite(v[3, 0])
    policy_arrows(cliff, q, path=shortest_path(cliff))
    q_heatmap(cliff, q)


def test_learning_curve_falls_panel():
    episodes = [{"episode": i, "return": 0.0, "steps": 10, "epsilon": 0.1, "falls": i % 2}
                for i in range(20)]
    assert len(learning_curve(episodes).axes) == 3
    assert len(learning_curve(episodes, show_falls=True).axes) == 4
    old = [{k: v for k, v in e.items() if k != "falls"} for e in episodes]  # older runs
    assert len(learning_curve(old, show_falls=True).axes) == 4


# --- shipped configs (seed 42): the lesson of the cliff experiment ---------------------------


def next_to_cliff(grid_map, cell):
    r, c = cell
    return any(n in grid_map.cliffs for n in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)))


@pytest.mark.parametrize("name, length, edge_walk", [("cliff-q", 13, True), ("cliff-sarsa", 15, False)])
def test_cliff_configs(tmp_path, project_root, name, length, edge_walk):
    result = run_training(project_root / "configs" / f"{name}.yaml", tmp_path / "run")
    m, path = result.grid_map, result.greedy_path
    assert result.metrics["greedy_reached_goal"] and result.metrics["greedy_length"] == length
    assert result.metrics["falls_total"] > 0
    walks_edge = any(next_to_cliff(m, a) and next_to_cliff(m, b) for a, b in zip(path, path[1:]))
    assert walks_edge is edge_walk  # Q-learning hugs the edge, SARSA keeps one row away
