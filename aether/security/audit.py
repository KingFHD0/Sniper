"""
Append-only audit log.

Every privileged action (vault read, kill-switch reset, config reload,
manual order) is recorded here. The log file is append-only on disk and
tamper-evident via a chained hash.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

import orjson


class AuditLog:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._last_hash: str = self._load_last_hash()

    def record(self, action: str, actor: str, details: dict[str, Any]) -> None:
        entry = {
            "ts": time.time(),
            "action": action,
            "actor": actor,
            "details": details,
            "prev": self._last_hash,
        }
        blob = orjson.dumps(entry)
        digest = hashlib.sha256(blob + self._last_hash.encode()).hexdigest()
        entry["hash"] = digest
        with self.path.open("ab") as fh:
            fh.write(orjson.dumps(entry) + b"\n")
        self._last_hash = digest

    def _load_last_hash(self) -> str:
        if not self.path.exists():
            return "genesis"
        last = ""
        with self.path.open("rb") as fh:
            for line in fh:
                last = line.decode("utf-8", errors="ignore")
        if not last:
            return "genesis"
        try:
            return orjson.loads(last).get("hash", "genesis")
        except orjson.JSONDecodeError:
            return "genesis"
