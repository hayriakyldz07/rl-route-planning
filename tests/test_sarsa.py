"""SARSA: the update rule, the order of choices in run_episode, config and determinism."""

import numpy as np
import pytest
import yaml

from routeplan.agent import QLearningAgent, run_episode
from routeplan.env import GridWorldEnv
from routeplan.maps import parse_map
from routeplan.train import ConfigError, normalize_config, run_training

UP, RIGHT, DOWN, LEFT = range(4)


# --- update rule ----------------------------------------------------------------------------


def test_single_sarsa_update_hand_computed():
    agent = QLearningAgent(2, alpha=0.5, gamma=0.9)
    agent.q[1] = [0.0, 2.0, 0.0, -1.0]  # max is 2.0, but the next action played is LEFT (-1.0)
    td = agent.update_sarsa(0, RIGHT, reward=-0.1, next_state=1, next_action=LEFT, terminated=False)
    # target = -0.1 + 0.9 * Q[1, LEFT] = -1.0 ; Q[0, RIGHT] = 0 + 0.5 * (-1.0 - 0) = -0.5
    assert td == pytest.approx(-1.0)
    assert agent.q[0, RIGHT] == pytest.approx(-0.5)


def test_q_learning_would_use_the_max_instead():
    agent = QLearningAgent(2, alpha=0.5, gamma=0.9)
    agent.q[1] = [0.0, 2.0, 0.0, -1.0]
    agent.update(0, RIGHT, reward=-0.1, next_state=1, terminated=False)
    assert agent.q[0, RIGHT] == pytest.approx(0.5 * (-0.1 + 0.9 * 2.0))  # 0.85


def test_sarsa_terminal_update_ignores_next_action():
    agent = QLearningAgent(2, alpha=0.5, gamma=0.9)
    agent.q[1] = 10.0
    agent.update_sarsa(0, RIGHT, reward=1.0, next_state=1, next_action=None, terminated=True)
    assert agent.q[0, RIGHT] == pytest.approx(0.5)


def test_sarsa_needs_next_action_unless_terminated():
    with pytest.raises(ValueError, match="next_action"):
        QLearningAgent(2).update_sarsa(0, RIGHT, 0.0, 1, None, terminated=False)


# --- order of choices in an episode -----------------------------------------------------------


class Scripted(QLearningAgent):
    """Plays a fixed list of actions and records every SARSA update it is asked to make."""

    def __init__(self, n_states, actions):
        super().__init__(n_states, seed=0)
        self.script = list(actions)
        self.calls = []

    def act(self, state, epsilon, rng=None):
        return self.script.pop(0)

    def update_sarsa(self, *args):
        self.calls.append(args)
        return super().update_sarsa(*args)


def test_sarsa_updates_with_the_action_it_then_plays():
    # S . G  (states 0 1 2). Played: RIGHT, LEFT, RIGHT, RIGHT.
    env = GridWorldEnv(parse_map("S.G"))
    agent = Scripted(3, [RIGHT, LEFT, RIGHT, RIGHT])
    result = run_episode(env, agent, epsilon=0.5, algorithm="sarsa")
    assert result.trajectory == [(0, 0), (0, 1), (0, 0), (0, 1), (0, 2)]
    assert agent.calls == [
        (0, RIGHT, -0.01, 1, LEFT, False),  # a' = LEFT is chosen before updating...
        (1, LEFT, -0.01, 0, RIGHT, False),  # ...and is the action played next
        (0, RIGHT, -0.01, 1, RIGHT, False),
        (1, RIGHT, 1.0, 2, None, True),  # G: no a' is chosen
    ]
    assert agent.script == []  # exactly 4 choices: none after reaching G


def test_sarsa_still_bootstraps_on_truncation():
    env = GridWorldEnv(parse_map("S.G"), max_steps_factor=1)  # 3 steps
    agent = Scripted(3, [LEFT] * 4)  # bump into the edge until the time limit
    result = run_episode(env, agent, epsilon=0.5, algorithm="sarsa")
    assert not result.success and result.steps == 3
    last = agent.calls[-1]
    assert last[4] == LEFT and last[5] is False  # a' chosen, bootstrapped (not terminal)
    assert agent.script == []  # the 4th choice is that a'


def test_unknown_algorithm_is_rejected():
    env = GridWorldEnv(parse_map("S.G"))
    with pytest.raises(ValueError, match="algorithm"):
        run_episode(env, QLearningAgent(3), 0.1, algorithm="sarsa_lambda")


def test_greedy_rollout_is_the_same_for_both():
    env = GridWorldEnv(parse_map("S..\n...\n..G"))
    agent = QLearningAgent(9, seed=0)
    agent.q = np.random.default_rng(1).normal(size=(9, 4))
    a = run_episode(env, agent, 0.0, learn=False, rng=np.random.default_rng(0))
    b = run_episode(env, agent, 0.0, learn=False, rng=np.random.default_rng(0), algorithm="sarsa")
    assert a.trajectory == b.trajectory


# --- config and training ----------------------------------------------------------------------


def test_algorithm_defaults_to_q_learning():
    assert normalize_config({"map": "m.txt"})["algorithm"] == "q_learning"
    assert normalize_config({"map": "m.txt", "algorithm": "sarsa"})["algorithm"] == "sarsa"


def test_algorithm_must_be_known():
    with pytest.raises(ConfigError, match="'algorithm' must be one of"):
        normalize_config({"map": "m.txt", "algorithm": "dqn"})


def sarsa_config(tmp_path, project_root):
    path = tmp_path / "sarsa.yaml"
    path.write_text(yaml.safe_dump({
        "map": str(project_root / "maps" / "cliff-4x12.txt"), "algorithm": "sarsa",
        "episodes": 200, "snapshot_every": 50,
        "epsilon": {"start": 0.1, "end": 0.1, "decay_fraction": 1.0},
    }), encoding="utf-8")
    return path


def test_sarsa_training_is_reproducible(tmp_path, project_root):
    cfg = sarsa_config(tmp_path, project_root)
    a = run_training(cfg, tmp_path / "a")
    b = run_training(cfg, tmp_path / "b")
    assert np.array_equal(np.load(a.run_dir / "q_table.npy"), np.load(b.run_dir / "q_table.npy"))
    assert a.metrics["algorithm"] == "sarsa"


def test_sarsa_and_q_learning_differ(tmp_path, project_root):
    cfg = sarsa_config(tmp_path, project_root)
    sarsa = run_training(cfg, tmp_path / "s").q
    raw = yaml.safe_load(cfg.read_text(encoding="utf-8")) | {"algorithm": "q_learning"}
    cfg.write_text(yaml.safe_dump(raw), encoding="utf-8")
    assert not np.array_equal(sarsa, run_training(cfg, tmp_path / "q").q)
