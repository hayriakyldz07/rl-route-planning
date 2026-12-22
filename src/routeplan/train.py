"""Training CLI.

    python -m routeplan.train --config configs/4x4.yaml [--run-dir runs/x]

Writes runs/<YYYYmmdd-HHMMSS>_<config-name>/ with config.yaml, events.jsonl,
q_table.npy, metrics.json and three PNGs (learning_curve, policy, q_heatmap),
then prints an ASCII policy and a summary.
Exit code: 0 after training (a non-optimal result only prints a warning);
2 for invalid config/map or an existing --run-dir.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import numpy as np
import yaml

from routeplan.agent import ALGORITHMS, EpsilonSchedule, QLearningAgent, run_episode
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.events import EventWriter
from routeplan.maps import Cell, GridMap, MapError, load_map
from routeplan.plots import write_run_plots

DEFAULT_CONFIG: dict[str, Any] = {
    "seed": 42,
    "episodes": 2000,
    "algorithm": "q_learning",
    "alpha": 0.1,
    "gamma": 0.99,
    "q_init": 0.0,
    "epsilon": {"start": 1.0, "end": 0.05, "decay_fraction": 0.7},
    "rewards": {"goal": 1.0, "step": -0.01, "wall": -0.1, "cliff": -1.0},
    "max_steps_factor": 4,
    "snapshot_every": 50,
}
RUNS_ROOT = Path("runs")
ARROWS = "^>v<"  # ASCII on purpose: Windows consoles may not encode Unicode arrows


class ConfigError(ValueError):
    """Invalid training config."""


# --- config -----------------------------------------------------------------------------------


def normalize_config(raw: dict[str, Any], source: str = "config") -> dict[str, Any]:
    """Fill defaults and reject unknown keys (a typo must not be silently ignored)."""
    if not isinstance(raw, dict):
        raise ConfigError(f"{source}: config must be a YAML mapping")
    if "map" not in raw:
        raise ConfigError(f"{source}: 'map' is required")
    unknown = set(raw) - set(DEFAULT_CONFIG) - {"map"}
    if unknown:
        raise ConfigError(f"{source}: unknown keys {sorted(unknown)}")

    cfg = copy.deepcopy(DEFAULT_CONFIG)
    cfg["map"] = str(raw["map"])
    for key, value in raw.items():
        if key == "map":
            continue
        if isinstance(DEFAULT_CONFIG[key], dict):
            if not isinstance(value, dict):
                raise ConfigError(f"{source}: '{key}' must be a mapping")
            sub_unknown = set(value) - set(DEFAULT_CONFIG[key])
            if sub_unknown:
                raise ConfigError(f"{source}: unknown keys in '{key}': {sorted(sub_unknown)}")
            cfg[key].update(value)
        else:
            cfg[key] = value

    for key in ("episodes", "max_steps_factor", "snapshot_every"):
        if not isinstance(cfg[key], int) or isinstance(cfg[key], bool) or cfg[key] < 1:
            raise ConfigError(f"{source}: '{key}' must be an integer >= 1, got {cfg[key]!r}")
    if not isinstance(cfg["seed"], int) or isinstance(cfg["seed"], bool) or cfg["seed"] < 0:
        raise ConfigError(f"{source}: 'seed' must be an integer >= 0, got {cfg['seed']!r}")
    if not isinstance(cfg["q_init"], (int, float)) or isinstance(cfg["q_init"], bool):
        raise ConfigError(f"{source}: 'q_init' must be a number, got {cfg['q_init']!r}")
    cfg["q_init"] = float(cfg["q_init"])
    if cfg["algorithm"] not in ALGORITHMS:
        raise ConfigError(
            f"{source}: 'algorithm' must be one of {list(ALGORITHMS)}, got {cfg['algorithm']!r}"
        )
    return cfg


def load_config(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    return normalize_config(yaml.safe_load(path.read_text(encoding="utf-8")), source=str(path))


def resolve_map_path(map_path: str, config_path: Path | None = None) -> Path:
    """Relative map paths are tried against the CWD, then the config dir and its parent."""
    p = Path(map_path)
    if p.is_absolute() or config_path is None:
        return p
    for base in (Path.cwd(), config_path.parent, config_path.parent.parent):
        if (base / p).exists():
            return base / p
    return p  # load_map raises FileNotFoundError naming this path


# --- terminal rendering -------------------------------------------------------------------------


def policy_ascii(grid_map: GridMap, q: np.ndarray, q_init: float = 0.0) -> str:
    """Greedy action per free cell as ^ > v <; '#' wall, '~' cliff, 'G' goal, '?' never updated.

    "Never updated" means the cell's Q-row still equals q_init everywhere.
    """
    rows = []
    for r in range(grid_map.height):
        row = []
        for c in range(grid_map.width):
            cell = (r, c)
            if cell in grid_map.walls:
                row.append("#")
            elif cell in grid_map.cliffs:
                row.append("~")
            elif cell == grid_map.goal:
                row.append("G")
            else:
                values = q[r * grid_map.width + c]
                unvisited = bool(np.all(values == q_init))
                row.append("?" if unvisited else ARROWS[int(np.argmax(values))])
        rows.append(" ".join(row))
    return "\n".join(rows)


def path_ascii(grid_map: GridMap, path: list[Cell]) -> str:
    """The map with the cells of `path` (other than S and G) marked '*'."""
    rows = [list(line) for line in grid_map.to_lines()]
    for r, c in path:
        if rows[r][c] == ".":
            rows[r][c] = "*"
    return "\n".join(" ".join(row) for row in rows)


# --- training -----------------------------------------------------------------------------------


@dataclass
class TrainResult:
    run_dir: Path
    metrics: dict[str, Any]
    grid_map: GridMap
    q: np.ndarray
    greedy_path: list[Cell]


Emit = Callable[[dict[str, Any]], None]
Progress = Callable[[int, int], None]


@dataclass
class TrainingSetup:
    """Everything a training run needs, built and validated before anything is written."""

    grid_map: GridMap
    cfg: dict[str, Any]
    env: GridWorldEnv
    agent: QLearningAgent
    schedule: EpsilonSchedule
    bfs_length: int | None

    @classmethod
    def build(cls, grid_map: GridMap, cfg: dict[str, Any]) -> TrainingSetup:
        """`cfg` must come from normalize_config. Raises ValueError for bad hyperparameters."""
        env = GridWorldEnv(grid_map, rewards=cfg["rewards"],
                           max_steps_factor=cfg["max_steps_factor"])
        agent = QLearningAgent(
            env.observation_space.n, env.action_space.n, cfg["alpha"], cfg["gamma"],
            seed=cfg["seed"], q_init=cfg["q_init"],
        )
        schedule = EpsilonSchedule(n_episodes=cfg["episodes"], **cfg["epsilon"])
        return cls(grid_map, cfg, env, agent, schedule, shortest_path_length(grid_map))


@dataclass
class LoopResult:
    setup: TrainingSetup
    episode_events: list[dict[str, Any]]
    greedy: list[Cell]  # final greedy rollout (agent's own RNG, as in v1)
    started: float  # time.perf_counter() at the start of the loop

    @property
    def agent(self) -> QLearningAgent:
        return self.setup.agent


def train_loop(setup: TrainingSetup, emit: Emit | None = None,
               progress: Progress | None = None) -> LoopResult:
    """The training loop shared by the CLI (events go to a file) and the demo (kept in memory).

    Emits run_start, one episode event per episode and a snapshot every `snapshot_every`
    episodes (and at the last one). It writes nothing itself; `emit` decides where events go.
    The RNG is consumed exactly as before the loop was extracted (regression tests).
    `progress(done, total)` is called after every episode.
    """
    emit = emit or (lambda event: None)
    grid_map, cfg, env, agent = setup.grid_map, setup.cfg, setup.env, setup.agent
    # Separate RNG for the greedy rollouts at snapshots: measuring the policy must not
    # consume the agent's RNG, or adding snapshots would change the training itself.
    eval_rng = np.random.default_rng([cfg["seed"], 1])
    n_episodes = cfg["episodes"]

    started = time.perf_counter()
    episode_events: list[dict[str, Any]] = []
    emit(
        {
            "type": "run_start",
            "config": cfg,
            "map": grid_map.to_lines(),
            "map_name": grid_map.name,
            "height": grid_map.height,
            "width": grid_map.width,
            "bfs_length": setup.bfs_length,
            "max_steps": env.max_steps,
            "started_at": datetime.now().isoformat(timespec="seconds"),
        }
    )
    ep = -1
    try:
        for ep in range(n_episodes):
            epsilon = setup.schedule(ep)
            result = run_episode(env, agent, epsilon, algorithm=cfg["algorithm"])
            episode_event = {
                "type": "episode",
                "episode": ep,
                "return": result.total_reward,
                "steps": result.steps,
                "epsilon": epsilon,
                "success": result.success,
                "falls": result.falls,
            }
            episode_events.append(episode_event)
            emit(episode_event)
            if ep % cfg["snapshot_every"] == 0 or ep == n_episodes - 1:
                snap_greedy = agent.greedy_path(env, rng=eval_rng)
                emit(
                    {
                        "type": "snapshot",
                        "episode": ep,
                        "trajectory": result.trajectory,
                        "q": agent.q.copy(),  # a listener may keep it; training goes on
                        "greedy_length": len(snap_greedy) - 1,
                        "greedy_reached_goal": snap_greedy[-1] == grid_map.goal,
                    }
                )
            if progress is not None:
                progress(ep + 1, n_episodes)
    except KeyboardInterrupt:
        emit({"type": "run_aborted", "episode": ep})
        raise

    greedy = agent.greedy_path(env)
    return LoopResult(setup, episode_events, greedy, started)


def make_run_dir(config_name: str, run_dir: str | Path | None = None) -> Path:
    if run_dir is not None:
        run_dir = Path(run_dir)
        if run_dir.exists():
            raise FileExistsError(f"run directory already exists: {run_dir} (refusing to overwrite)")
        run_dir.mkdir(parents=True)
        return run_dir
    base = RUNS_ROOT / f"{datetime.now():%Y%m%d-%H%M%S}_{config_name}"
    candidate, i = base, 1
    while candidate.exists():  # two runs of the same config within one second
        candidate, i = base.with_name(f"{base.name}-{i}"), i + 1
    candidate.mkdir(parents=True)
    return candidate


def run_training(config_path: str | Path, run_dir: str | Path | None = None) -> TrainResult:
    config_path = Path(config_path)
    cfg = load_config(config_path)

    # Validate everything before creating the run directory: a bad map or bad
    # hyperparameter must not leave an empty run behind.
    grid_map = load_map(resolve_map_path(cfg["map"], config_path))
    setup = TrainingSetup.build(grid_map, cfg)
    agent, bfs_length, n_episodes = setup.agent, setup.bfs_length, cfg["episodes"]

    run_dir = make_run_dir(config_path.stem, run_dir)
    (run_dir / "config.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )

    with EventWriter(run_dir / "events.jsonl") as events:
        loop = train_loop(setup, emit=events.write)
        episode_events, greedy = loop.episode_events, loop.greedy
        returns = [e["return"] for e in episode_events]
        steps = [e["steps"] for e in episode_events]
        successes = [e["success"] for e in episode_events]
        falls = [e["falls"] for e in episode_events]

        reached = greedy[-1] == grid_map.goal
        greedy_length = len(greedy) - 1
        optimal = reached and greedy_length == bfs_length
        duration = time.perf_counter() - loop.started

        last = slice(-100, None)
        metrics = {
            "map": grid_map.name,
            "episodes": n_episodes,
            "seed": cfg["seed"],
            "algorithm": cfg["algorithm"],
            "q_init": cfg["q_init"],
            "bfs_length": bfs_length,
            "greedy_length": greedy_length,
            "greedy_reached_goal": reached,
            "optimal": optimal,
            "greedy_path": greedy,
            "final_epsilon": setup.schedule(n_episodes - 1),
            "success_rate_last_100": float(np.mean(successes[last])),
            "mean_steps_last_100": float(np.mean(steps[last])),
            "mean_return_last_100": float(np.mean(returns[last])),
            "falls_total": int(np.sum(falls)),
            "mean_falls_last_100": float(np.mean(falls[last])),
            "duration_s": round(duration, 3),
        }
        agent.save(run_dir / "q_table.npy")
        (run_dir / "metrics.json").write_text(
            json.dumps(metrics, indent=2), encoding="utf-8"
        )
        write_run_plots(run_dir, grid_map, agent.q, episode_events, greedy, bfs_length,
                        q_init=cfg["q_init"])
        # run_end is written last: once a reader sees it, every output file exists.
        events.write(
            {
                "type": "run_end",
                "greedy_length": greedy_length,
                "greedy_reached_goal": reached,
                "bfs_length": bfs_length,
                "optimal": optimal,
                "duration_s": round(duration, 3),
            }
        )

    return TrainResult(run_dir, metrics, grid_map, agent.q.copy(), greedy)


def summary_text(result: TrainResult) -> str:
    m = result.metrics
    verdict = "OPTIMAL" if m["optimal"] else "NOT OPTIMAL"
    greedy = m["greedy_length"] if m["greedy_reached_goal"] else f"{m['greedy_length']} (goal not reached)"
    return "\n".join(
        [
            f"Map {m['map']} | {m['algorithm']} | episodes {m['episodes']} | seed {m['seed']} "
            f"| {m['duration_s']:.2f}s",
            f"BFS shortest path: {m['bfs_length']} | greedy path: {greedy} | {verdict}",
            f"Last 100 episodes: success {m['success_rate_last_100']:.0%}, "
            f"mean steps {m['mean_steps_last_100']:.1f}, mean return {m['mean_return_last_100']:.3f}"
            + (f", mean falls {m['mean_falls_last_100']:.2f} (total {m['falls_total']})"
               if result.grid_map.cliffs else ""),
            "",
            "Policy (greedy action per cell):",
            policy_ascii(result.grid_map, result.q, result.metrics["q_init"]),
            "",
            "Greedy path:",
            path_ascii(result.grid_map, result.greedy_path),
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m routeplan.train",
        description="Train a tabular Q-learning (or SARSA) agent."
    )
    parser.add_argument("--config", required=True, help="YAML config, e.g. configs/4x4.yaml")
    parser.add_argument("--run-dir", help="output directory (must not exist)")
    args = parser.parse_args(argv)

    try:
        result = run_training(args.config, args.run_dir)
    except (ConfigError, MapError, FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(summary_text(result))
    if not result.metrics["optimal"]:
        print(
            "\nWARNING: greedy policy is not optimal "
            f"(greedy {result.metrics['greedy_length']} vs BFS {result.metrics['bfs_length']}). "
            "Try more episodes or a different epsilon schedule.",
            file=sys.stderr,
        )
    print(f"\nRun directory: {result.run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
