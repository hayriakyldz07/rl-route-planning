import json

import numpy as np
import pytest

from routeplan.events import EventWriter, read_events


def test_write_then_read(tmp_path):
    path = tmp_path / "events.jsonl"
    with EventWriter(path) as w:
        w.write({"type": "a", "x": 1})
        w.write({"type": "b", "y": [1, 2]})
    events, offset = read_events(path)
    assert events == [{"type": "a", "x": 1}, {"type": "b", "y": [1, 2]}]
    assert offset == path.stat().st_size


def test_lines_are_flushed_immediately(tmp_path):
    # A second reader must see each event before the writer is closed.
    path = tmp_path / "events.jsonl"
    w = EventWriter(path)
    w.write({"type": "a"})
    assert read_events(path)[0] == [{"type": "a"}]
    w.close()


def test_incremental_reading(tmp_path):
    path = tmp_path / "events.jsonl"
    w = EventWriter(path)
    w.write({"type": "a"})
    first, offset = read_events(path)
    w.write({"type": "b"})
    w.write({"type": "c"})
    second, offset2 = read_events(path, offset)
    assert [e["type"] for e in first] == ["a"]
    assert [e["type"] for e in second] == ["b", "c"]
    assert read_events(path, offset2) == ([], offset2)  # nothing new
    w.close()


def test_partial_last_line_is_retried(tmp_path):
    path = tmp_path / "events.jsonl"
    complete = json.dumps({"type": "a"}) + "\n"
    partial = json.dumps({"type": "b", "value": 123})
    half = len(partial) // 2
    path.write_bytes((complete + partial[:half]).encode())

    events, offset = read_events(path)
    assert events == [{"type": "a"}]
    assert offset == len(complete)  # stops before the half-written line

    with open(path, "ab") as f:  # the writer finishes the line
        f.write((partial[half:] + "\n").encode())
    events, _ = read_events(path, offset)
    assert events == [{"type": "b", "value": 123}]


def test_only_partial_line(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_bytes(b'{"type": "a"')
    assert read_events(path) == ([], 0)


def test_empty_file(tmp_path):
    path = tmp_path / "events.jsonl"
    path.touch()
    assert read_events(path) == ([], 0)


def test_corrupt_complete_line_is_skipped(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_bytes(b'{"type": "a"}\nnot json\n{"type": "b"}\n')
    events, _ = read_events(path)
    assert [e["type"] for e in events] == ["a", "b"]


def test_numpy_and_tuples_are_serialised(tmp_path):
    path = tmp_path / "events.jsonl"
    with EventWriter(path) as w:
        w.write(
            {
                "type": "snapshot",
                "q": np.array([[0.5, -0.1]]),
                "n": np.int64(3),
                "f": np.float32(0.25),
                "ok": np.bool_(True),
                "trajectory": [(0, 0), (0, 1)],
            }
        )
    (event,), _ = read_events(path)
    assert event["q"] == [[0.5, -0.1]]
    assert event["n"] == 3 and event["f"] == 0.25 and event["ok"] is True
    assert event["trajectory"] == [[0, 0], [0, 1]]


def test_type_is_required(tmp_path):
    with EventWriter(tmp_path / "e.jsonl") as w, pytest.raises(ValueError, match="type"):
        w.write({"x": 1})


def test_appends_to_existing_file(tmp_path):
    path = tmp_path / "events.jsonl"
    with EventWriter(path) as w:
        w.write({"type": "a"})
    with EventWriter(path) as w:
        w.write({"type": "b"})
    assert [e["type"] for e in read_events(path)[0]] == ["a", "b"]
