"""
Durable snapshot store.

Atomic write-then-rename so a crash during persistence cannot corrupt the
last-known-good state. Snapshots are orjson-encoded for speed and stability.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import orjson


class SnapshotStore:
    def __init__(self, root: str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, agent: str) -> Path:
        return self.root / f"{agent}.snapshot.json"

    def save(self, agent: str, state: dict[str, Any]) -> None:
        tmp = self.path_for(agent).with_suffix(".tmp")
        tmp.write_bytes(orjson.dumps(state, option=orjson.OPT_INDENT_2))
        os.replace(tmp, self.path_for(agent))

    def load(self, agent: str) -> dict[str, Any] | None:
        p = self.path_for(agent)
        if not p.exists():
            return None
        try:
            return orjson.loads(p.read_bytes())
        except orjson.JSONDecodeError:
            return None
