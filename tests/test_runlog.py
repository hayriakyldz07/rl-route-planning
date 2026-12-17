import json
import os
import time

import pytest

from routeplan.runlog import (
    ABORTED, FINISHED, INVALID, RUNNING, STALLED, STARTING, RunLog, list_runs,
)
from routeplan.train import run_training

START = {"type": "run_start", "config": {"episodes": 3}, "map": ["S.", ".G"],
         "map_name": "2x2", "height": 2, "width": 2, "bfs_length": 2}


def write_lines(path, events, tail=""):
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
        f.write(tail)


def test_list_runs_newest_first_and_flags_invalid(tmp_path):
    for name in ("20261201-000000_a", "20261203-000000_c", "20261202-000000_b"):
        (tmp_path / name).mkdir()
    (tmp_path / "20261201-000000_a" / "events.jsonl").write_text("")
    (tmp_path / "20261203-000000_c" / "events.jsonl").write_text("")
    (tmp_path / "notes.txt").write_text("not a run")
    runs = list_runs(tmp_path)
    assert [r.name for r in runs] == ["20261203-000000_c", "20261202-000000_b", "20261201-000000_a"]
    assert [r.valid for r in runs] == [True, False, True]
    assert list_runs(tmp_path / "missing") == []


def test_incremental_refresh_and_partial_line(tmp_path):
    ev = tmp_path / "events.jsonl"
    log = RunLog(tmp_path)
    assert log.status() == INVALID

    write_lines(ev, [START], tail='{"type": "episode", "epi')  # half-written line
    assert log.refresh() == 1
    assert log.status() == RUNNING and log.episodes == []

    write_lines(ev, [], tail='sode": 0, "return": 1, "steps": 2, "epsilon": 1, "success": true}\n')
    assert log.refresh() == 1  # the completed line is read exactly once
    assert [e["episode"] for e in log.episodes] == [0]
    assert log.refresh() == 0

    write_lines(ev, [{"type": "run_end", "greedy_length": 2, "optimal": True}])
    log.refresh()
    assert log.status() == FINISHED


def test_status_starting_aborted_and_stalled(tmp_path):
    ev = tmp_path / "events.jsonl"
    ev.write_text("")
    log = RunLog(tmp_path)
    log.refresh()
    assert log.status() == STARTING

    write_lines(ev, [START])
    log.refresh()
    old = time.time() - 120
    os.utime(ev, (old, old))
    assert log.status() == STALLED

    write_lines(ev, [{"type": "run_aborted", "episode": 1}])
    log.refresh()
    assert log.status() == ABORTED


def test_replaced_file_is_reread(tmp_path):
    ev = tmp_path / "events.jsonl"
    write_lines(ev, [START, {"type": "episode", "episode": 0}])
    log = RunLog(tmp_path)
    log.refresh()
    ev.write_text(json.dumps(START) + "\n")  # shorter than the old offset
    log.refresh()
    assert log.start is not None and log.episodes == []


@pytest.fixture(scope="module")
def trained(tmp_path_factory, request):
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    return run_training(root / "configs" / "4x4.yaml", tmp_path_factory.mktemp("rl") / "run")


def test_real_run_snapshots_and_greedy_path(trained):
    log = RunLog(trained.run_dir)
    log.refresh()
    assert log.status() == FINISHED
    assert log.total_episodes == len(log.episodes) == 250
    assert log.grid_map.name == "4x4" and log.bfs_length == 4

    last = log.snapshot(log.snapshots[-1]["episode"])
    path = log.greedy_path(last["q"])
    assert log.is_optimal(path) and path == trained.greedy_path

    first = log.snapshot(0)  # after one episode the greedy policy cannot reach G
    assert not log.is_optimal(log.greedy_path(first["q"]))
    assert log.episode(10)["episode"] == 10
    with pytest.raises(KeyError):
        log.snapshot(3)


def test_q_init_defaults_for_old_runs(tmp_path):
    ev = tmp_path / "events.jsonl"
    write_lines(ev, [START])  # a v1 run_start has no q_init
    log = RunLog(tmp_path)
    log.refresh()
    assert log.q_init == 0.0

    other = tmp_path / "new"
    other.mkdir()
    write_lines(other / "events.jsonl", [{**START, "config": {"episodes": 3, "q_init": 1.0}}])
    log2 = RunLog(other)
    log2.refresh()
    assert log2.q_init == 1.0
