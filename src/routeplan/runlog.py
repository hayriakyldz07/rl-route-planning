"""Read-side model of a run directory, for the dashboard (no Streamlit imports here).

RunLog follows a run's events.jsonl incrementally: each refresh() reads only the
bytes appended since the last call, so a dashboard can poll a run while it trains.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from routeplan.agent import QLearningAgent
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.events import read_events
from routeplan.maps import Cell, GridMap, parse_map

EVENTS_FILE = "events.jsonl"
# A run with no run_end whose log has not grown for this long is reported as stalled
# (e.g. the training process was killed without writing run_aborted).
STALL_SECONDS = 60.0

RUNNING, FINISHED, ABORTED, STALLED, STARTING, INVALID = (
    "running", "finished", "aborted", "stalled", "starting", "invalid"
)


@dataclass(frozen=True)
class RunInfo:
    name: str
    path: Path
    valid: bool  # has an events.jsonl


def list_runs(root: str | Path) -> list[RunInfo]:
    """Run directories under root, newest first (names start with a timestamp)."""
    root = Path(root)
    if not root.is_dir():
        return []
    dirs = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True)
    return [RunInfo(p.name, p, (p / EVENTS_FILE).is_file()) for p in dirs]


@dataclass
class RunLog:
    path: Path
    offset: int = 0
    start: dict[str, Any] | None = None
    episodes: list[dict[str, Any]] = field(default_factory=list)
    snapshots: list[dict[str, Any]] = field(default_factory=list)
    end: dict[str, Any] | None = None
    aborted: dict[str, Any] | None = None
    _grid_map: GridMap | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def events_path(self) -> Path:
        return self.path / EVENTS_FILE

    def _reset(self) -> None:
        self.offset = 0
        self.start = self.end = self.aborted = None
        self.episodes, self.snapshots = [], []
        self._grid_map = None

    def refresh(self) -> int:
        """Read events appended since the last call; returns how many were new."""
        if not self.events_path.is_file():
            return 0
        if self.events_path.stat().st_size < self.offset:  # file was replaced: start over
            self._reset()
        events, self.offset = read_events(self.events_path, self.offset)
        for event in events:
            kind = event.get("type")
            if kind == "run_start":
                self.start = event
            elif kind == "episode":
                self.episodes.append(event)
            elif kind == "snapshot":
                self.snapshots.append(event)
            elif kind == "run_end":
                self.end = event
            elif kind == "run_aborted":
                self.aborted = event
        return len(events)

    # --- derived state ---------------------------------------------------------------------------

    def status(self, now: float | None = None) -> str:
        if not self.events_path.is_file():
            return INVALID
        if self.end is not None:
            return FINISHED
        if self.aborted is not None:
            return ABORTED
        idle = (now or time.time()) - self.events_path.stat().st_mtime
        if idle > STALL_SECONDS:
            return STALLED
        return RUNNING if self.start is not None else STARTING

    @property
    def total_episodes(self) -> int | None:
        return None if self.start is None else int(self.start["config"]["episodes"])

    @property
    def q_init(self) -> float:
        """Initial Q value of the run (0.0 for runs made before Phase 2)."""
        return 0.0 if self.start is None else float(self.start["config"].get("q_init", 0.0))

    @property
    def bfs_length(self) -> int | None:
        return None if self.start is None else self.start["bfs_length"]

    @property
    def grid_map(self) -> GridMap:
        if self.start is None:
            raise ValueError(f"{self.name}: no run_start event yet")
        if self._grid_map is None:
            self._grid_map = parse_map(
                "\n".join(self.start["map"]), name=self.start.get("map_name", "map")
            )
        return self._grid_map

    def snapshot(self, episode: int) -> dict[str, Any]:
        for snap in self.snapshots:
            if snap["episode"] == episode:
                return snap
        raise KeyError(f"{self.name}: no snapshot at episode {episode}")

    def episode(self, episode: int) -> dict[str, Any] | None:
        if 0 <= episode < len(self.episodes) and self.episodes[episode]["episode"] == episode:
            return self.episodes[episode]
        return next((e for e in self.episodes if e["episode"] == episode), None)

    def greedy_path(self, q: Any) -> list[Cell]:
        """Greedy (epsilon = 0) rollout of the given Q-table on this run's map and config."""
        cfg = self.start["config"]
        env = GridWorldEnv(self.grid_map, rewards=cfg["rewards"],
                           max_steps_factor=cfg["max_steps_factor"])
        agent = QLearningAgent(env.observation_space.n, env.action_space.n,
                               cfg["alpha"], cfg["gamma"], seed=cfg["seed"])
        agent.q = np.asarray(q, dtype=np.float64)
        return agent.greedy_path(env)

    def is_optimal(self, path: list[Cell]) -> bool:
        return path[-1] == self.grid_map.goal and len(path) - 1 == shortest_path_length(
            self.grid_map
        )
