import subprocess
import sys

import numpy as np
import pytest

from routeplan.evaluate import RunError, evaluate_run, main
from routeplan.train import run_training


@pytest.fixture(scope="module")
def trained_4x4(tmp_path_factory):
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    return run_training(root / "configs" / "4x4.yaml", tmp_path_factory.mktemp("ev") / "run").run_dir


def test_optimal_run_exits_zero(trained_4x4, capsys):
    assert main(["--run", str(trained_4x4)]) == 0
    out = capsys.readouterr().out
    assert "OPTIMAL" in out and "NOT OPTIMAL" not in out


def test_evaluation_matches_training_metrics(trained_4x4):
    ev = evaluate_run(trained_4x4)
    assert ev.optimal and ev.greedy_length == ev.bfs_length == 4
    assert ev.greedy_length == ev.stored_metrics["greedy_length"]


def test_broken_q_exits_one(trained_4x4, tmp_path, capsys):
    # Copy the run, then make every state prefer 'up': the agent bumps the top edge forever.
    import shutil

    run = tmp_path / "broken"
    shutil.copytree(trained_4x4, run)
    q = np.zeros((16, 4))
    q[:, 0] = 1.0
    np.save(run / "q_table.npy", q)

    ev = evaluate_run(run)
    assert not ev.reached_goal and not ev.optimal
    assert ev.greedy_length == 4 * 16  # cut off at max_steps
    assert main(["--run", str(run)]) == 1
    out = capsys.readouterr().out
    assert "goal not reached" in out
    assert "NOTE: metrics.json" in out  # disagrees with the stored (optimal) metrics


def test_missing_run_dir_exits_two(tmp_path, capsys):
    assert main(["--run", str(tmp_path / "nope")]) == 2
    assert "not found" in capsys.readouterr().err


def test_run_without_q_table(tmp_path):
    (tmp_path / "events.jsonl").write_text("")
    with pytest.raises(RunError, match="q_table.npy"):
        evaluate_run(tmp_path)


def test_run_without_run_start(tmp_path):
    np.save(tmp_path / "q_table.npy", np.zeros((4, 4)))
    (tmp_path / "events.jsonl").write_text('{"type": "episode", "episode": 0}\n')
    with pytest.raises(RunError, match="no run_start"):
        evaluate_run(tmp_path)


def test_cli_module_entry_point(trained_4x4, project_root):
    proc = subprocess.run(
        [sys.executable, "-m", "routeplan.evaluate", "--run", str(trained_4x4)],
        cwd=project_root, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert "BFS shortest path: 4" in proc.stdout
