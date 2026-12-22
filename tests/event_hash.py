"""A fingerprint of a run's event stream, for regression tests.

Time-dependent fields (started_at, duration_s) are dropped; everything else, including
every Q-table snapshot, goes into the hash. Two runs with the same config and seed must
give the same fingerprint.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

VOLATILE_KEYS = ("started_at", "duration_s")


def normalize_event(event: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in event.items() if k not in VOLATILE_KEYS}


def events_hash(events: Iterable[dict[str, Any]]) -> str:
    digest = hashlib.sha256()
    for event in events:
        digest.update(json.dumps(normalize_event(event), sort_keys=True).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def normalized_event_hash(path: str | Path) -> str:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return events_hash(json.loads(line) for line in lines if line.strip())
