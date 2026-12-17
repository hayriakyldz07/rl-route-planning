import warnings

import pytest
from gymnasium.utils.env_checker import check_env

from routeplan.env import GridWorldEnv, Rewards
from routeplan.maps import load_map, parse_map

UP, RIGHT, DOWN, LEFT = range(4)


@pytest.fixture
def env4(project_root) -> GridWorldEnv:
    # S . . #
    # . # . .
    # . # G #
    # . . . #
    env = GridWorldEnv(load_map(project_root / "maps" / "4x4.txt"))
    env.reset(seed=0)
    return env


@pytest.fixture
def env2() -> GridWorldEnv:
    env = GridWorldEnv(parse_map("S.\n.G"))
    env.reset(seed=0)
    return env


# --- spaces and encoding ------------------------------------------------------------------


def test_spaces(env4):
    assert env4.observation_space.n == 16
    assert env4.action_space.n == 4


def test_state_encoding_round_trip(env4):
    assert env4.cell_to_state((2, 3)) == 11
    for s in range(16):
        assert env4.cell_to_state(env4.state_to_cell(s)) == s


@pytest.mark.parametrize("name, max_steps", [("2x2", 16), ("4x4", 64), ("8x8", 256)])
def test_max_steps_scales_with_size(project_root, name, max_steps):
    assert GridWorldEnv(load_map(project_root / "maps" / f"{name}.txt")).max_steps == max_steps


# --- reset --------------------------------------------------------------------------------


def test_reset_returns_start(env4):
    env4.step(RIGHT)
    obs, info = env4.reset(seed=123)
    assert obs == 0
    assert info["cell"] == (0, 0)
    assert env4.elapsed_steps == 0


def test_step_before_reset_raises(project_root):
    env = GridWorldEnv(load_map(project_root / "maps" / "2x2.txt"))
    with pytest.raises(RuntimeError, match="reset"):
        env.step(RIGHT)


# --- dynamics and rewards -----------------------------------------------------------------


def test_normal_move(env4):
    obs, reward, terminated, truncated, info = env4.step(RIGHT)
    assert obs == 1 and info["cell"] == (0, 1)
    assert reward == pytest.approx(-0.01)
    assert not terminated and not truncated
    assert info["hit_wall"] is False


def test_wall_bump_stays_and_is_penalised(env4):
    env4.step(RIGHT)  # (0,1); below is the wall (1,1)
    obs, reward, terminated, truncated, info = env4.step(DOWN)
    assert info["cell"] == (0, 1) and obs == 1
    assert reward == pytest.approx(-0.1)
    assert info["hit_wall"] is True
    assert env4.elapsed_steps == 2  # the bump still counts as a step


@pytest.mark.parametrize("action", [UP, LEFT])
def test_boundary_bump_behaves_like_wall(env4, action):
    obs, reward, terminated, truncated, info = env4.step(action)
    assert info["cell"] == (0, 0)
    assert reward == pytest.approx(-0.1)
    assert info["hit_wall"] is True


def test_reaching_goal_terminates(env4):
    for a in (RIGHT, RIGHT, DOWN):
        _, reward, terminated, _, _ = env4.step(a)
        assert reward == pytest.approx(-0.01) and not terminated
    obs, reward, terminated, truncated, info = env4.step(DOWN)
    assert info["cell"] == (2, 2) and obs == 10
    assert reward == pytest.approx(1.0)
    assert terminated and not truncated


def test_step_after_termination_raises(env2):
    env2.step(RIGHT)
    env2.step(DOWN)
    with pytest.raises(RuntimeError, match="reset"):
        env2.step(LEFT)


def test_truncation_at_max_steps(env2):
    # Bump into the top edge until time runs out (max_steps = 4*2*2 = 16).
    for i in range(1, 16):
        *_, terminated, truncated, _ = env2.step(UP)
        assert not terminated and not truncated, i
    _, reward, terminated, truncated, _ = env2.step(UP)
    assert truncated and not terminated
    assert reward == pytest.approx(-0.1)


def test_goal_on_last_step_is_terminated_not_truncated(env2):
    for _ in range(14):
        env2.step(UP)
    env2.step(RIGHT)
    _, reward, terminated, truncated, _ = env2.step(DOWN)  # step 16 == max_steps
    assert env2.elapsed_steps == env2.max_steps
    assert terminated and not truncated
    assert reward == pytest.approx(1.0)


def test_invalid_action_raises(env4):
    with pytest.raises(ValueError, match="invalid action"):
        env4.step(4)


def test_custom_rewards_and_factor():
    env = GridWorldEnv(
        parse_map("S.\n.G"), rewards={"goal": 10, "step": -1, "wall": -5}, max_steps_factor=2
    )
    env.reset()
    assert env.max_steps == 8
    assert env.step(UP)[1] == -5
    assert env.step(RIGHT)[1] == -1
    assert env.step(DOWN)[1] == 10


def test_unknown_reward_key_rejected():
    with pytest.raises(ValueError, match="unknown reward keys"):
        Rewards.from_mapping({"goal": 1, "bonus": 2})


def test_deterministic_dynamics(project_root):
    actions = [RIGHT, DOWN, DOWN, LEFT, RIGHT, RIGHT, DOWN, UP, RIGHT, DOWN]
    runs = []
    for seed in (0, 1):
        env = GridWorldEnv(load_map(project_root / "maps" / "8x8.txt"))
        env.reset(seed=seed)
        runs.append([env.step(a)[:4] for a in actions])
    assert runs[0] == runs[1]


# --- rendering ----------------------------------------------------------------------------


def test_render_ascii(project_root):
    env = GridWorldEnv(load_map(project_root / "maps" / "4x4.txt"), render_mode="ansi")
    env.reset()
    assert env.render() == "A..#\n.#..\n.#G#\n...#"
    env.step(RIGHT)
    assert env.render() == "SA.#\n.#..\n.#G#\n...#"


# --- Gymnasium API conformance ------------------------------------------------------------


@pytest.mark.parametrize("name", ["2x2", "4x4", "8x8"])
def test_check_env(project_root, name):
    env = GridWorldEnv(load_map(project_root / "maps" / f"{name}.txt"), render_mode="ansi")
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # any checker warning fails the test...
        # ...except this one: it only says the checker can't try *other* render modes
        # without gymnasium.make(); we have exactly one mode ('ansi'), so there is none to try.
        warnings.filterwarnings("ignore", message=".*alternative render modes.*")
        check_env(env, skip_render_check=False)
