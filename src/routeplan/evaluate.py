"""Evaluation CLI: re-check a finished run against BFS.

    python -m routeplan.evaluate --run runs/<id>

Rebuilds the map from the run's own events.jsonl (run_start), loads q_table.npy,
rolls out the greedy policy (epsilon = 0) and compares its length with BFS. Nothing
stored in metrics.json is trusted; it is only reported if it disagrees.
Exit code: 0 optimal, 1 not optimal, 2 the run directory is unusable.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from routeplan.agent import QLearningAgent
from routeplan.bfs import shortest_path_length
from routeplan.env import GridWorldEnv
from routeplan.events import read_events
from routeplan.maps import Cell, GridMap, MapError, parse_map
from routeplan.train import path_ascii, policy_ascii


class RunError(ValueError):
    """The run directory is missing files or has no usable run_start event."""


@dataclass
class Evaluation:
    run_dir: Path
    grid_map: GridMap
    agent: QLearningAgent
    greedy_path: list[Cell]
    greedy_length: int
    reached_goal: bool
    bfs_length: int
    optimal: bool
    stored_metrics: dict[str, Any] | None


def load_run_start(run_dir: Path) -> dict[str, Any]:
    events_path = run_dir / "events.jsonl"
    if not events_path.exists():
        raise RunError(f"{run_dir}: no events.jsonl")
    events, _ = read_events(events_path)
    for event in events:
        if event.get("type") == "run_start":
            return event
    raise RunError(f"{run_dir}: events.jsonl has no run_start event")


def evaluate_run(run_dir: str | Path) -> Evaluation:
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise RunError(f"run directory not found: {run_dir}")
    q_path = run_dir / "q_table.npy"
    if not q_path.exists():
        raise RunError(f"{run_dir}: no q_table.npy (training unfinished or aborted?)")

    start = load_run_start(run_dir)
    cfg = start["config"]
    grid_map = parse_map("\n".join(start["map"]), name=start.get("map_name", "map"))
    env = GridWorldEnv(grid_map, rewards=cfg["rewards"], max_steps_factor=cfg["max_steps_factor"])
    agent = QLearningAgent(
        env.observation_space.n, env.action_space.n, cfg["alpha"], cfg["gamma"],
        seed=cfg["seed"], q_init=cfg.get("q_init", 0.0),  # runs before Phase 2 have no q_init
    )
    agent.load(q_path)

    path = agent.greedy_path(env)
    reached = path[-1] == grid_map.goal
    greedy_length = len(path) - 1
    bfs_length = shortest_path_length(grid_map)

    metrics_path = run_dir / "metrics.json"
    stored = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else None
    return Evaluation(
        run_dir=run_dir,
        grid_map=grid_map,
        agent=agent,
        greedy_path=path,
        greedy_length=greedy_length,
        reached_goal=reached,
        bfs_length=bfs_length,
        optimal=reached and greedy_length == bfs_length,
        stored_metrics=stored,
    )


def report_text(ev: Evaluation) -> str:
    verdict = "OPTIMAL" if ev.optimal else "NOT OPTIMAL"
    greedy = str(ev.greedy_length) if ev.reached_goal else f"{ev.greedy_length} (goal not reached)"
    lines = [
        f"Run {ev.run_dir} | map {ev.grid_map.name} ({ev.grid_map.height}x{ev.grid_map.width})",
        f"BFS shortest path: {ev.bfs_length} | greedy path: {greedy} | {verdict}",
        "",
        "Policy (greedy action per cell):",
        policy_ascii(ev.grid_map, ev.agent.q, ev.agent.q_init),
        "",
        "Greedy path:",
        path_ascii(ev.grid_map, ev.greedy_path),
    ]
    stored = ev.stored_metrics
    if stored is not None and (
        stored.get("greedy_length") != ev.greedy_length or stored.get("optimal") != ev.optimal
    ):
        lines += [
            "",
            f"NOTE: metrics.json says greedy {stored.get('greedy_length')}, "
            f"optimal {stored.get('optimal')}; this evaluation differs "
            "(possible cause: tied Q-values broken differently).",
        ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m routeplan.evaluate",
        description="Compare a trained run's greedy path with the BFS shortest path.",
    )
    parser.add_argument("--run", required=True, help="run directory, e.g. runs/20261217-101500_4x4")
    args = parser.parse_args(argv)

    try:
        ev = evaluate_run(args.run)
    except KeyError as exc:
        print(f"error: run_start event is missing field {exc}", file=sys.stderr)
        return 2
    except (RunError, MapError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(report_text(ev))
    return 0 if ev.optimal else 1


if __name__ == "__main__":
    sys.exit(main())
