"""Tabular Q-learning agent, epsilon schedule and a single-episode runner."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from routeplan.env import GridWorldEnv
from routeplan.maps import Cell


class EpsilonSchedule:
    """Exponentially decaying epsilon.

    epsilon(ep) = max(end, start * decay**ep), with decay chosen so that epsilon reaches
    `end` exactly at episode `decay_fraction * n_episodes` and stays there afterwards.
    """

    def __init__(self, start: float, end: float, decay_fraction: float, n_episodes: int):
        if not 0 < end <= start <= 1:
            raise ValueError(f"need 0 < end <= start <= 1, got start={start}, end={end}")
        if not 0 < decay_fraction <= 1:
            raise ValueError(f"decay_fraction must be in (0, 1], got {decay_fraction}")
        if n_episodes < 1:
            raise ValueError(f"n_episodes must be >= 1, got {n_episodes}")
        self.start = start
        self.end = end
        self.decay_fraction = decay_fraction
        self.n_episodes = n_episodes
        self.decay = (end / start) ** (1.0 / (decay_fraction * n_episodes))

    def __call__(self, episode: int) -> float:
        return max(self.end, self.start * self.decay**episode)


class QLearningAgent:
    """Q-table of shape (n_states, n_actions), initialised to zero."""

    def __init__(
        self,
        n_states: int,
        n_actions: int = 4,
        alpha: float = 0.1,
        gamma: float = 0.99,
        seed: int | None = None,
    ):
        if not 0 < alpha <= 1:
            raise ValueError(f"alpha must be in (0, 1], got {alpha}")
        if not 0 <= gamma <= 1:
            raise ValueError(f"gamma must be in [0, 1], got {gamma}")
        self.n_states = n_states
        self.n_actions = n_actions
        self.alpha = alpha
        self.gamma = gamma
        self.q = np.zeros((n_states, n_actions), dtype=np.float64)
        self.rng = np.random.default_rng(seed)

    # --- acting ------------------------------------------------------------------------------

    def greedy_action(self, state: int) -> int:
        """argmax_a Q[state, a]; ties are broken uniformly at random with the seeded RNG."""
        row = self.q[state]
        best = np.flatnonzero(row == row.max())
        if len(best) == 1:
            return int(best[0])
        return int(self.rng.choice(best))

    def act(self, state: int, epsilon: float) -> int:
        """Epsilon-greedy: random action with probability epsilon, else greedy."""
        if self.rng.random() < epsilon:
            return int(self.rng.integers(self.n_actions))
        return self.greedy_action(state)

    # --- learning ----------------------------------------------------------------------------

    def update(
        self, state: int, action: int, reward: float, next_state: int, terminated: bool
    ) -> float:
        """One Q-learning step; returns the TD error.

        Q[s,a] += alpha * (r + gamma * max_a' Q[s',a'] * (1 - terminated) - Q[s,a])
        Truncation is NOT passed here: a time-limit cut keeps bootstrapping from s'.
        """
        future = 0.0 if terminated else self.gamma * float(self.q[next_state].max())
        td_error = reward + future - self.q[state, action]
        self.q[state, action] += self.alpha * td_error
        return float(td_error)

    # --- persistence ---------------------------------------------------------------------------

    def save(self, path: str | Path) -> None:
        np.save(Path(path), self.q)

    def load(self, path: str | Path) -> None:
        q = np.load(Path(path))
        if q.shape != self.q.shape:
            raise ValueError(f"Q-table shape {q.shape} does not match agent {self.q.shape}")
        self.q = q.astype(np.float64)

    # --- evaluation ----------------------------------------------------------------------------

    def greedy_path(self, env: GridWorldEnv) -> list[Cell]:
        """One rollout with epsilon=0 and no learning. Always ends within env.max_steps.

        Returns the visited cells including the start. The goal was reached iff
        path[-1] == env.grid_map.goal; the path length in steps is len(path) - 1.
        """
        return run_episode(env, self, epsilon=0.0, learn=False).trajectory


@dataclass
class EpisodeResult:
    total_reward: float  # undiscounted sum of rewards
    steps: int
    success: bool  # reached the goal (terminated), not cut off by the time limit
    trajectory: list[Cell] = field(default_factory=list)  # cells visited, start included


def run_episode(
    env: GridWorldEnv, agent: QLearningAgent, epsilon: float, learn: bool = True
) -> EpisodeResult:
    """Play one episode from reset() to terminated/truncated, optionally updating Q."""
    state, info = env.reset()
    trajectory = [info["cell"]]
    total_reward = 0.0
    while True:
        action = agent.act(state, epsilon)
        next_state, reward, terminated, truncated, info = env.step(action)
        if learn:
            agent.update(state, action, reward, next_state, terminated)
        trajectory.append(info["cell"])
        total_reward += reward
        state = next_state
        if terminated or truncated:
            return EpisodeResult(total_reward, env.elapsed_steps, terminated, trajectory)
