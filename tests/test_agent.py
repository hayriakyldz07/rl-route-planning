import numpy as np
import pytest

from routeplan.agent import EpsilonSchedule, QLearningAgent, run_episode
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.maps import load_map, parse_map

UP, RIGHT, DOWN, LEFT = range(4)


# --- Q update (hand-computed) ---------------------------------------------------------------


def test_single_update_hand_computed():
    agent = QLearningAgent(n_states=3, alpha=0.1, gamma=0.99)
    agent.q[1] = [0.5, 0.2, -0.3, 0.0]
    # target = r + gamma * max Q[s'] = -0.01 + 0.99 * 0.5 = 0.485
    # Q[0,1] = 0 + 0.1 * (0.485 - 0) = 0.0485
    td = agent.update(state=0, action=1, reward=-0.01, next_state=1, terminated=False)
    assert td == pytest.approx(0.485)
    assert agent.q[0, 1] == pytest.approx(0.0485)
    assert np.count_nonzero(agent.q[0]) == 1  # only (s, a) changes


def test_update_moves_toward_existing_value():
    agent = QLearningAgent(n_states=2, alpha=0.5, gamma=0.9)
    agent.q[0, 2] = 0.4
    agent.q[1] = [0.0, 1.0, 0.0, 0.0]
    # target = 0 + 0.9 * 1.0 = 0.9 ; Q = 0.4 + 0.5 * (0.9 - 0.4) = 0.65
    agent.update(0, 2, 0.0, 1, terminated=False)
    assert agent.q[0, 2] == pytest.approx(0.65)


def test_terminal_update_ignores_bootstrap():
    agent = QLearningAgent(n_states=2, alpha=0.1, gamma=0.99)
    agent.q[1] = [5.0, 5.0, 5.0, 5.0]  # must be ignored: there is no future after the goal
    agent.update(0, 1, reward=1.0, next_state=1, terminated=True)
    assert agent.q[0, 1] == pytest.approx(0.1)


def test_converges_to_fixed_point():
    # Repeating the same terminal transition drives Q toward the reward.
    agent = QLearningAgent(n_states=2, alpha=0.1)
    for _ in range(500):
        agent.update(0, 0, 1.0, 1, terminated=True)
    assert agent.q[0, 0] == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize("kwargs", [{"alpha": 0}, {"alpha": 1.5}, {"gamma": -0.1}, {"gamma": 2}])
def test_invalid_hyperparameters(kwargs):
    with pytest.raises(ValueError):
        QLearningAgent(n_states=4, **kwargs)


# --- epsilon schedule ---------------------------------------------------------------------


def test_epsilon_schedule_endpoints():
    sched = EpsilonSchedule(start=1.0, end=0.05, decay_fraction=0.7, n_episodes=1000)
    assert sched(0) == pytest.approx(1.0)
    assert sched(700) == pytest.approx(0.05)
    assert sched(699) > 0.05
    assert sched(701) == 0.05  # clamped
    assert sched(999) == 0.05


def test_epsilon_schedule_halfway_is_geometric_mean():
    # Exponential decay: halfway through the decay window, eps = sqrt(start * end).
    sched = EpsilonSchedule(1.0, 0.05, 0.5, 1000)
    assert sched(250) == pytest.approx(np.sqrt(0.05))


def test_epsilon_schedule_monotone():
    sched = EpsilonSchedule(1.0, 0.05, 0.7, 300)
    values = [sched(ep) for ep in range(300)]
    assert all(a >= b for a, b in zip(values, values[1:]))
    assert min(values) >= 0.05


def test_epsilon_schedule_full_fraction_and_constant():
    assert EpsilonSchedule(1.0, 0.1, 1.0, 10)(10) == pytest.approx(0.1)
    const = EpsilonSchedule(0.2, 0.2, 0.7, 10)
    assert {const(ep) for ep in range(10)} == {0.2}


@pytest.mark.parametrize(
    "args",
    [(1.0, 0.0, 0.7, 10), (0.1, 0.5, 0.7, 10), (1.5, 0.05, 0.7, 10), (1.0, 0.05, 0.0, 10),
     (1.0, 0.05, 1.2, 10), (1.0, 0.05, 0.7, 0)],
)
def test_epsilon_schedule_invalid(args):
    with pytest.raises(ValueError):
        EpsilonSchedule(*args)


# --- acting / tie-break -----------------------------------------------------------------------


def test_greedy_picks_argmax():
    agent = QLearningAgent(n_states=1, seed=0)
    agent.q[0] = [0.1, 0.3, -0.2, 0.0]
    assert {agent.act(0, epsilon=0.0) for _ in range(50)} == {RIGHT}


def test_epsilon_one_explores_all_actions():
    agent = QLearningAgent(n_states=1, seed=0)
    agent.q[0] = [0.0, 1.0, 0.0, 0.0]
    counts = np.bincount([agent.act(0, epsilon=1.0) for _ in range(4000)], minlength=4)
    assert (counts > 800).all()  # roughly uniform (expected 1000 each)


def test_tie_break_is_random_among_best_only():
    agent = QLearningAgent(n_states=1, seed=0)
    agent.q[0] = [0.5, 0.5, 0.1, 0.5]
    picks = {agent.greedy_action(0) for _ in range(200)}
    assert picks == {UP, RIGHT, LEFT}  # never the worse action, and not always the first one


def test_tie_break_reproducible_with_seed():
    def picks(seed):
        agent = QLearningAgent(n_states=1, seed=seed)  # all-zero row: every action tied
        return [agent.act(0, epsilon=0.3) for _ in range(100)]

    assert picks(7) == picks(7)
    assert picks(7) != picks(8)


# --- greedy_path ------------------------------------------------------------------------------


@pytest.fixture
def env4(project_root):
    # S . . #
    # . # . .
    # . # G #
    # . . . #
    return GridWorldEnv(load_map(project_root / "maps" / "4x4.txt"))


def test_greedy_path_follows_q(env4):
    agent = QLearningAgent(env4.observation_space.n, seed=0)
    for cell, action in [((0, 0), RIGHT), ((0, 1), RIGHT), ((0, 2), DOWN), ((1, 2), DOWN)]:
        agent.q[env4.cell_to_state(cell), action] = 1.0
    assert agent.greedy_path(env4) == [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]


def test_greedy_path_loop_is_cut_at_max_steps(env4):
    agent = QLearningAgent(env4.observation_space.n, seed=0)
    agent.q[env4.cell_to_state((0, 0)), UP] = 1.0  # bumps the edge forever
    path = agent.greedy_path(env4)
    assert len(path) - 1 == env4.max_steps
    assert path[-1] != env4.grid_map.goal
    assert agent.q[0, UP] == 1.0  # greedy_path does not learn


# --- persistence ------------------------------------------------------------------------------


def test_save_load_round_trip(tmp_path):
    agent = QLearningAgent(n_states=5, seed=0)
    agent.q = np.random.default_rng(1).normal(size=(5, 4))
    agent.save(tmp_path / "q.npy")
    other = QLearningAgent(n_states=5)
    other.load(tmp_path / "q.npy")
    assert np.array_equal(agent.q, other.q)


def test_load_shape_mismatch(tmp_path):
    QLearningAgent(n_states=5).save(tmp_path / "q.npy")
    with pytest.raises(ValueError, match="shape"):
        QLearningAgent(n_states=6).load(tmp_path / "q.npy")


# --- run_episode and learning end-to-end ------------------------------------------------------


def test_run_episode_records_trajectory():
    env = GridWorldEnv(parse_map("S.\n.G"))
    agent = QLearningAgent(env.observation_space.n, seed=0)
    agent.q[0, RIGHT] = agent.q[1, DOWN] = 1.0
    result = run_episode(env, agent, epsilon=0.0, learn=False)
    assert result.trajectory == [(0, 0), (0, 1), (1, 1)]
    assert result.steps == 2 and result.success
    assert result.total_reward == pytest.approx(-0.01 + 1.0)


def train(env, episodes, seed=42):
    agent = QLearningAgent(env.observation_space.n, alpha=0.1, gamma=0.99, seed=seed)
    sched = EpsilonSchedule(1.0, 0.05, 0.7, episodes)
    for ep in range(episodes):
        run_episode(env, agent, sched(ep))
    return agent


@pytest.mark.parametrize("name, episodes", [("2x2", 300), ("4x4", 2000)])
def test_agent_learns_shortest_path(project_root, name, episodes):
    grid_map = load_map(project_root / "maps" / f"{name}.txt")
    env = GridWorldEnv(grid_map)
    path = train(env, episodes).greedy_path(env)
    assert path[-1] == grid_map.goal
    assert len(path) - 1 == shortest_path_length(grid_map)


def test_training_is_reproducible(project_root):
    env = GridWorldEnv(load_map(project_root / "maps" / "4x4.txt"))
    assert np.array_equal(train(env, 200, seed=3).q, train(env, 200, seed=3).q)


# --- Phase 2: q_init and external RNG -----------------------------------------------------------


def test_q_init_fills_table_and_defines_unvisited():
    agent = QLearningAgent(n_states=3, q_init=1.0)
    assert np.all(agent.q == 1.0) and agent.q_init == 1.0
    assert agent.is_unvisited(0)
    agent.update(state=0, action=2, reward=-0.01, next_state=1, terminated=False)
    assert not agent.is_unvisited(0) and agent.is_unvisited(1)
    assert QLearningAgent(n_states=2).q_init == 0.0  # v1 default


def test_optimistic_update_hand_computed():
    agent = QLearningAgent(n_states=2, alpha=0.1, gamma=0.99, q_init=1.0)
    # target = -0.01 + 0.99 * max Q[1] (= 1.0) = 0.98 ; Q[0,0] = 1 + 0.1 * (0.98 - 1) = 0.998
    agent.update(state=0, action=0, reward=-0.01, next_state=1, terminated=False)
    assert agent.q[0, 0] == pytest.approx(0.998)
    # Tried action now looks worse than the untried ones (still 1.0): greedy moves on.
    assert agent.greedy_action(0) != 0


def test_external_rng_leaves_agent_rng_untouched(env4):
    agent = QLearningAgent(env4.observation_space.n, seed=7)  # all-zero Q: every choice is a tie
    before = agent.rng.bit_generator.state
    other = np.random.default_rng(123)
    for _ in range(20):
        agent.act(0, epsilon=0.5, rng=other)
    agent.greedy_path(env4, rng=other)
    assert agent.rng.bit_generator.state == before


def test_greedy_path_with_own_rng_is_deterministic(env4):
    agent = QLearningAgent(env4.observation_space.n, seed=7)
    a = agent.greedy_path(env4, rng=np.random.default_rng(5))
    b = agent.greedy_path(env4, rng=np.random.default_rng(5))
    assert a == b
