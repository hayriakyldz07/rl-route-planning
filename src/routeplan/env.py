"""Deterministic GridWorld environment with the standard Gymnasium API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import gymnasium as gym
from gymnasium import spaces

from routeplan.maps import ACTION_DELTAS, Cell, GridMap

ACTION_NAMES = ("up", "right", "down", "left")


@dataclass(frozen=True)
class Rewards:
    goal: float = 1.0
    step: float = -0.01
    wall: float = -0.1
    cliff: float = -1.0  # Phase 2; maps without '~' never use it

    @classmethod
    def from_mapping(cls, values: Mapping[str, float] | None) -> Rewards:
        values = dict(values or {})
        unknown = set(values) - {"goal", "step", "wall", "cliff"}
        if unknown:
            raise ValueError(f"unknown reward keys: {sorted(unknown)}")
        return cls(**{k: float(v) for k, v in values.items()})


class GridWorldEnv(gym.Env):
    """Agent moves on a fixed grid from S to G.

    Observation: state = row * width + col  (Discrete(H*W))
    Actions:     0=up, 1=right, 2=down, 3=left  (Discrete(4))
    Step order:
      1. Blocked (wall or grid edge): stay in place, reward = rewards.wall.
      2. Cliff ('~'): reward = rewards.cliff, the agent is sent back to S,
         info["fell"] = True; the episode goes on (terminated = False).
      3. Otherwise move. Reaching G: reward = rewards.goal, terminated = True.
      4. Otherwise: reward = rewards.step.
      5. If the step count reaches max_steps and G was not reached: truncated = True.
    """

    metadata = {"render_modes": ["ansi"], "render_fps": 4}

    def __init__(
        self,
        grid_map: GridMap,
        rewards: Rewards | Mapping[str, float] | None = None,
        max_steps_factor: int = 4,
        render_mode: str | None = None,
    ):
        if render_mode is not None and render_mode not in self.metadata["render_modes"]:
            raise ValueError(f"unsupported render_mode {render_mode!r}")
        if max_steps_factor < 1:
            raise ValueError("max_steps_factor must be >= 1")
        self.grid_map = grid_map
        self.rewards = rewards if isinstance(rewards, Rewards) else Rewards.from_mapping(rewards)
        self.max_steps = int(max_steps_factor) * grid_map.n_cells
        self.render_mode = render_mode

        self.observation_space = spaces.Discrete(grid_map.n_cells)
        self.action_space = spaces.Discrete(len(ACTION_DELTAS))

        self._cell: Cell = grid_map.start
        self._steps = 0
        self._done = True  # must call reset() before step()

    # --- state encoding --------------------------------------------------------------------

    def cell_to_state(self, cell: Cell) -> int:
        return cell[0] * self.grid_map.width + cell[1]

    def state_to_cell(self, state: int) -> Cell:
        return divmod(int(state), self.grid_map.width)

    @property
    def agent_cell(self) -> Cell:
        return self._cell

    @property
    def elapsed_steps(self) -> int:
        return self._steps

    # --- Gymnasium API -----------------------------------------------------------------------

    def reset(
        self, *, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[int, dict[str, Any]]:
        super().reset(seed=seed)  # seeds self.np_random (unused: dynamics are deterministic)
        self._cell = self.grid_map.start
        self._steps = 0
        self._done = False
        return self.cell_to_state(self._cell), {"cell": self._cell}

    def step(self, action: int) -> tuple[int, float, bool, bool, dict[str, Any]]:
        if self._done:
            raise RuntimeError("episode is over; call reset() before step()")
        if not self.action_space.contains(action):
            raise ValueError(f"invalid action {action!r}; expected 0..{self.action_space.n - 1}")

        target = self.grid_map.move(self._cell, int(action))
        hit_wall = target == self._cell
        fell = target in self.grid_map.cliffs
        terminated = False
        if hit_wall:
            reward = self.rewards.wall
        elif fell:
            reward = self.rewards.cliff
            self._cell = self.grid_map.start
        else:
            self._cell = target
            if target == self.grid_map.goal:
                reward = self.rewards.goal
                terminated = True
            else:
                reward = self.rewards.step

        self._steps += 1
        truncated = not terminated and self._steps >= self.max_steps
        self._done = terminated or truncated
        info = {"cell": self._cell, "hit_wall": hit_wall, "fell": fell}
        return self.cell_to_state(self._cell), float(reward), terminated, truncated, info

    def render(self) -> str | None:
        if self.render_mode is None:
            gym.logger.warn("render() called without render_mode; use render_mode='ansi'")
            return None
        return self.render_ascii()

    def render_ascii(self) -> str:
        """The map as text with the agent shown as 'A' (always available, any render_mode)."""
        rows = [list(line) for line in self.grid_map.to_lines()]
        r, c = self._cell
        rows[r][c] = "A"
        return "\n".join("".join(row) for row in rows)
