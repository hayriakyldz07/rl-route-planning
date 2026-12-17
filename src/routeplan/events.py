"""Append-only JSON-lines event log: training writes it, the dashboard reads it.

One JSON object per line, flushed after every line, so a reader in another process
can follow a run while it is still training. A reader may see the last line only
half-written; read_events() leaves such a line for the next call.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np


def _to_json(obj: Any) -> Any:
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, Path):
        return str(obj)
    raise TypeError(f"object of type {type(obj).__name__} is not JSON serializable")


class EventWriter:
    """Writes one event per line and flushes immediately."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        # newline="\n": same bytes on every OS, so byte offsets mean the same everywhere.
        self._file = open(self.path, "a", encoding="utf-8", newline="\n")

    def write(self, event: dict[str, Any]) -> None:
        if "type" not in event:
            raise ValueError("every event needs a 'type' field")
        self._file.write(json.dumps(event, default=_to_json, ensure_ascii=False) + "\n")
        self._file.flush()

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> EventWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def read_events(path: str | Path, from_offset: int = 0) -> tuple[list[dict[str, Any]], int]:
    """Read complete events starting at byte `from_offset`.

    Returns (events, next_offset). Only lines ending in '\\n' are consumed: a trailing
    partial line (still being written) is left for the next call, which should pass
    `next_offset`. A complete line that is not valid JSON is skipped.
    """
    with open(path, "rb") as f:
        f.seek(from_offset)
        data = f.read()
    last_newline = data.rfind(b"\n")
    if last_newline == -1:
        return [], from_offset

    events = []
    for raw in data[: last_newline + 1].splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events, from_offset + last_newline + 1
