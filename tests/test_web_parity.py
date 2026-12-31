"""The browser demo (web/routeplan.js) must reproduce the Python demo exactly.

Runs web/test/parity.js with Node and compares its output with routeplan.demo: the same
random draws, the same mazes, and for whole training runs the same snapshots, final path,
step count, film-strip phases and final Q-table. Skipped when Node is not installed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from routeplan import demo
from routeplan.bfs import shortest_path_length
from routeplan.mazegen import generate_maze

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run_js(spec: dict) -> dict:
    out = subprocess.run([NODE, str(ROOT / "web" / "test" / "parity.js"), json.dumps(spec)],
                         capture_output=True, text=True, check=True, timeout=300)
    return json.loads(out.stdout)


def test_random_draws_match_numpy():
    seeds = [0, 1, 42, 9999, [42, 2, 0], [42, 2, 380], [7, 1]]
    js = run_js({"draws": [[s, 50] for s in seeds]})["draws"]
    for seed, got in zip(seeds, js):
        rng = np.random.default_rng(seed)
        assert got["random"] == rng.random()
        assert got["integers"] == [int(rng.integers(7)) for _ in range(50)]


def test_mazes_match_the_python_generator():
    cases = [[size, loop, seed] for size in demo.SIZES for loop in demo.LOOPS.values()
             for seed in (1, 2, 3, 17, 123, 9999)]
    js = run_js({"mazes": cases})["mazes"]
    for (size, loop, seed), lines in zip(cases, js):
        assert lines == generate_maze(size, seed, loop), (size, loop, seed)


@pytest.mark.parametrize("case", [[9, 0.0, 1], [9, 0.25, 7], [15, 0.05, 1], [15, 0.25, 123], [31, 0.05, 1]])
def test_training_runs_match_the_python_demo(case):
    size, loop, seed = case
    got = run_js({"runs": [case]})["runs"][0]
    maze = demo.make_maze(size, loop, seed)
    run = demo.train_in_memory(maze, demo.DEMO_EPISODES[(size, loop)])
    w = maze.width
    assert got["bfs"] == shortest_path_length(maze) == run.bfs_length
    assert got["greedy"] == [r * w + c for r, c in run.greedy]
    assert got["env_steps"] == run.env_steps
    assert got["snapshots"] == [[s.episode, s.reached, s.length] for s in run.snapshots]
    assert np.array_equal(np.array(got["last_q"]), run.snapshots[-1].q.ravel())
    frames = demo.film_frames(run.snapshots, run.bfs_length)
    assert got["frames"] == [[f.snapshot.episode, f.label] for f in frames]
