"""The shared training loop (Phase 3, ADR 0018).

Extracting train_loop from run_training must change nothing a user can see:
- the Phase 2 configs (q_init, SARSA, cliffs) still give bit-identical Q-tables, and
- every config still writes the same event stream (all snapshots included).
The references in tests/data/phase2_q_tables were saved with the code BEFORE the refactor.
"""

import json

import numpy as np
import pytest

from event_hash import events_hash, normalize_event, normalized_event_hash
from routeplan.events import _to_json
from routeplan.maps import load_map
from routeplan.train import TrainingSetup, load_config, run_training, train_loop

PHASE2 = ["maze-15x15", "cliff-q", "cliff-sarsa"]
ALL_CONFIGS = ["2x2", "4x4", "8x8", *PHASE2]


@pytest.fixture(scope="module")
def references(request):
    root = request.config.rootpath
    data = root / "tests" / "data" / "phase2_q_tables"
    return data, json.loads((data / "events_sha256.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ALL_CONFIGS)
def test_refactor_keeps_q_tables_and_event_streams(project_root, tmp_path, references, name):
    data, hashes = references
    result = run_training(project_root / "configs" / f"{name}.yaml", tmp_path / "run")
    assert normalized_event_hash(result.run_dir / "events.jsonl") == hashes[name]
    if name in PHASE2:
        assert np.array_equal(result.q, np.load(data / f"{name}.npy"))


def as_json(event):
    """The event exactly as EventWriter would store it."""
    return json.loads(json.dumps(event, default=_to_json))


def setup_for(project_root, name):
    cfg = load_config(project_root / "configs" / f"{name}.yaml")
    return TrainingSetup.build(load_map(project_root / cfg["map"]), cfg)


@pytest.mark.parametrize("name", ["8x8", "cliff-sarsa"])
def test_events_in_memory_equal_events_on_disk(project_root, tmp_path, name):
    collected = []
    train_loop(setup_for(project_root, name), emit=collected.append)

    result = run_training(project_root / "configs" / f"{name}.yaml", tmp_path / "run")
    on_disk = [json.loads(line) for line in
               (result.run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    assert on_disk[-1]["type"] == "run_end"  # written by run_training, not by the loop
    assert [normalize_event(as_json(e)) for e in collected] == \
        [normalize_event(e) for e in on_disk[:-1]]
    assert events_hash(as_json(e) for e in collected) == events_hash(on_disk[:-1])


def test_snapshots_keep_their_own_q(project_root):
    collected = []
    loop = train_loop(setup_for(project_root, "4x4"), emit=collected.append)
    snaps = [e for e in collected if e["type"] == "snapshot"]
    assert len(snaps) > 2
    # The first snapshot is taken after episode 0; it must not change as training goes on.
    assert not np.array_equal(snaps[0]["q"], loop.agent.q)
    assert np.array_equal(snaps[-1]["q"], loop.agent.q)


def test_loop_writes_nothing_and_reports_progress(project_root, tmp_path, monkeypatch):
    setup = setup_for(project_root, "4x4")  # load the map before leaving the project dir
    monkeypatch.chdir(tmp_path)
    calls = []
    loop = train_loop(setup, progress=lambda done, total: calls.append((done, total)))
    n = setup.cfg["episodes"]
    assert calls[0] == (1, n) and calls[-1] == (n, n) and len(calls) == n
    assert list(tmp_path.iterdir()) == []
    assert loop.greedy[-1] == setup.grid_map.goal


def test_setup_rejects_bad_hyperparameters(project_root):
    cfg = load_config(project_root / "configs" / "4x4.yaml")
    grid_map = load_map(project_root / cfg["map"])
    with pytest.raises(ValueError):
        TrainingSetup.build(grid_map, {**cfg, "alpha": 0.0})
