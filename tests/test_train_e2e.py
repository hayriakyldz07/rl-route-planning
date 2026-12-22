import json
import subprocess
import sys

import numpy as np
import pytest
import yaml

from routeplan.events import read_events
from routeplan.maps import MapError
from routeplan.train import ConfigError, normalize_config, policy_ascii, run_training


@pytest.fixture
def config_dir(project_root):
    return project_root / "configs"


def write_config(tmp_path, project_root, **overrides):
    cfg = {"map": str(project_root / "maps" / "2x2.txt"), "episodes": 60, "snapshot_every": 20}
    cfg.update(overrides)
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return path


# --- full training on the shipped configs -----------------------------------------------------


@pytest.mark.parametrize("name", ["2x2", "4x4"])
def test_shipped_config_trains_to_optimal(tmp_path, config_dir, name):
    result = run_training(config_dir / f"{name}.yaml", tmp_path / "run")
    run_dir = result.run_dir

    for fname in ("config.yaml", "events.jsonl", "q_table.npy", "metrics.json",
                  "learning_curve.png", "policy.png", "q_heatmap.png"):
        assert (run_dir / fname).exists(), fname

    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["optimal"] is True
    assert metrics["greedy_length"] == metrics["bfs_length"]
    assert metrics["greedy_reached_goal"] is True


def test_event_stream_structure(tmp_path, config_dir):
    result = run_training(config_dir / "2x2.yaml", tmp_path / "run")
    events, _ = read_events(result.run_dir / "events.jsonl")
    n = result.metrics["episodes"]  # 50

    assert events[0]["type"] == "run_start"
    assert events[0]["map"] == ["S.", ".G"]
    assert (events[0]["height"], events[0]["width"], events[0]["bfs_length"]) == (2, 2, 2)
    assert events[0]["config"]["episodes"] == n
    assert events[-1]["type"] == "run_end"
    assert events[-1]["optimal"] is True

    episodes = [e for e in events if e["type"] == "episode"]
    assert [e["episode"] for e in episodes] == list(range(n))
    assert set(episodes[0]) == {"type", "episode", "return", "steps", "epsilon", "success", "falls"}
    assert all(e["falls"] == 0 for e in episodes)  # no cliffs on this map
    assert episodes[0]["epsilon"] == 1.0

    snapshots = [e for e in events if e["type"] == "snapshot"]
    assert [s["episode"] for s in snapshots] == [*range(0, 50, 5), 49]
    last = snapshots[-1]
    assert np.array(last["q"]).shape == (4, 4)
    assert last["trajectory"][0] == [0, 0] and last["trajectory"][-1] == [1, 1]
    assert np.array_equal(np.array(last["q"]), np.load(result.run_dir / "q_table.npy"))


def test_same_config_and_seed_give_identical_q(tmp_path, config_dir):
    a = run_training(config_dir / "4x4.yaml", tmp_path / "a").run_dir
    b = run_training(config_dir / "4x4.yaml", tmp_path / "b").run_dir
    assert np.array_equal(np.load(a / "q_table.npy"), np.load(b / "q_table.npy"))


def test_config_copy_is_effective_config(tmp_path, project_root):
    cfg_path = write_config(tmp_path, project_root)  # only map, episodes, snapshot_every given
    run_dir = run_training(cfg_path, tmp_path / "run").run_dir
    saved = yaml.safe_load((run_dir / "config.yaml").read_text(encoding="utf-8"))
    assert saved["episodes"] == 60
    assert saved["alpha"] == 0.1 and saved["epsilon"]["end"] == 0.05  # defaults filled in


# --- failures -----------------------------------------------------------------------------------


def test_existing_run_dir_is_not_overwritten(tmp_path, project_root):
    cfg_path = write_config(tmp_path, project_root)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "keep.txt").write_text("precious")
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        run_training(cfg_path, run_dir)
    assert (run_dir / "keep.txt").read_text() == "precious"
    assert not (run_dir / "events.jsonl").exists()


def test_bad_map_fails_before_creating_run_dir(tmp_path, project_root):
    bad = tmp_path / "bad.txt"
    bad.write_text("S..\n###\n..G\n")
    cfg_path = write_config(tmp_path, project_root, map=str(bad))
    with pytest.raises(MapError, match="no path"):
        run_training(cfg_path, tmp_path / "run")
    assert not (tmp_path / "run").exists()


def test_bad_hyperparameter_fails_before_creating_run_dir(tmp_path, project_root):
    cfg_path = write_config(tmp_path, project_root, alpha=0)
    with pytest.raises(ValueError, match="alpha"):
        run_training(cfg_path, tmp_path / "run")
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize(
    "raw, pattern",
    [
        ({"episodes": 10}, "'map' is required"),
        ({"map": "m.txt", "episods": 10}, "unknown keys"),
        ({"map": "m.txt", "rewards": {"gaol": 1}}, "unknown keys in 'rewards'"),
        ({"map": "m.txt", "episodes": 0}, "'episodes' must be an integer >= 1"),
        ({"map": "m.txt", "snapshot_every": 2.5}, "'snapshot_every'"),
        ({"map": "m.txt", "epsilon": 0.1}, "'epsilon' must be a mapping"),
    ],
)
def test_config_validation(raw, pattern):
    with pytest.raises(ConfigError, match=pattern):
        normalize_config(raw)


def test_partial_nested_config_keeps_other_defaults():
    cfg = normalize_config({"map": "m.txt", "epsilon": {"end": 0.1}})
    assert cfg["epsilon"] == {"start": 1.0, "end": 0.1, "decay_fraction": 0.7}


# --- rendering ----------------------------------------------------------------------------------


def test_policy_ascii(project_root):
    from routeplan.maps import load_map

    m = load_map(project_root / "maps" / "2x2.txt")
    q = np.zeros((4, 4))
    q[0, 1] = 0.9  # S: right
    q[1, 2] = 0.9  # (0,1): down
    assert policy_ascii(m, q) == "> v\n? G"


# --- CLI ----------------------------------------------------------------------------------------


def run_cli(*args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "routeplan.train", *args],
        cwd=cwd, capture_output=True, text=True, timeout=120,
    )


def test_cli_trains_and_prints_run_dir(tmp_path, project_root):
    run_dir = tmp_path / "cli_run"
    proc = run_cli("--config", "configs/2x2.yaml", "--run-dir", str(run_dir), cwd=project_root)
    assert proc.returncode == 0, proc.stderr
    assert "OPTIMAL" in proc.stdout
    assert f"Run directory: {run_dir}" in proc.stdout
    assert (run_dir / "metrics.json").exists()


def test_cli_existing_run_dir_exit_code(tmp_path, project_root):
    proc = run_cli("--config", "configs/2x2.yaml", "--run-dir", str(tmp_path), cwd=project_root)
    assert proc.returncode == 2
    assert "already exists" in proc.stderr


def test_cli_non_optimal_still_exits_zero(tmp_path, project_root):
    # 1 episode on 4x4 cannot learn the path: warning, but exit code 0 (SPEC: CLI).
    cfg = write_config(tmp_path, project_root, map=str(project_root / "maps" / "4x4.txt"), episodes=1)
    proc = run_cli("--config", str(cfg), "--run-dir", str(tmp_path / "run"), cwd=project_root)
    assert proc.returncode == 0, proc.stderr
    assert "NOT OPTIMAL" in proc.stdout
    assert "WARNING" in proc.stderr


# --- Phase 2: q_init, greedy at snapshots, maze config ---------------------------------------------


def test_snapshots_carry_greedy_length(tmp_path, config_dir):
    result = run_training(config_dir / "4x4.yaml", tmp_path / "run")
    events, _ = read_events(result.run_dir / "events.jsonl")
    snapshots = [e for e in events if e["type"] == "snapshot"]
    assert all({"greedy_length", "greedy_reached_goal"} <= set(s) for s in snapshots)
    first, last = snapshots[0], snapshots[-1]
    assert not (first["greedy_reached_goal"] and first["greedy_length"] == 4)  # after 1 episode
    assert last["greedy_reached_goal"] and last["greedy_length"] == result.metrics["greedy_length"]


def test_q_init_config(tmp_path, project_root):
    cfg_path = write_config(tmp_path, project_root, q_init=1)
    result = run_training(cfg_path, tmp_path / "run")
    saved = yaml.safe_load((result.run_dir / "config.yaml").read_text(encoding="utf-8"))
    assert saved["q_init"] == 1.0 and result.metrics["q_init"] == 1.0
    assert normalize_config({"map": "m.txt"})["q_init"] == 0.0


@pytest.mark.parametrize("bad", [True, "high", None])
def test_q_init_must_be_a_number(bad):
    with pytest.raises(ConfigError, match="'q_init' must be a number"):
        normalize_config({"map": "m.txt", "q_init": bad})


def test_policy_ascii_respects_q_init(project_root):
    from routeplan.maps import load_map

    m = load_map(project_root / "maps" / "2x2.txt")
    q = np.full((4, 4), 1.0)
    q[0, 1] = 0.5  # S was updated: its best action is still an untried one (value 1.0)
    assert policy_ascii(m, q, q_init=1.0) == "^ ?\n? G"
    assert policy_ascii(m, q) == "^ ^\n^ G"  # with q_init = 0 nothing looks unvisited


def test_maze_15x15_trains_to_optimal(tmp_path, config_dir):
    result = run_training(config_dir / "maze-15x15.yaml", tmp_path / "run")
    assert result.metrics["optimal"] is True
    assert result.metrics["bfs_length"] == 60
