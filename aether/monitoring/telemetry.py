"""
In-memory telemetry store.

Acts as the source-of-truth for the UI layer — the UI never queries agents
directly. Numbers flow: agents → bus events → MonitoringAgent → TelemetryStore
→ UI poller.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from threading import RLock
from typing import Any


@dataclass(slots=True)
class TelemetryStore:
    equity_curve: deque[tuple[float, float]] = field(default_factory=lambda: deque(maxlen=5000))
    fills: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=500))
    regime: str = "ranging"
    latency_ms_p95: float = 0.0
    gross_exposure: float = 0.0
    drawdown: float = 0.0
    win_rate: float = 0.0
    dropped_events: int = 0
    _lock: RLock = field(default_factory=RLock)

    def record_fill(self, fill: dict[str, Any]) -> None:
        with self._lock:
            self.fills.append(fill)

    def push_equity(self, ts: float, equity: float) -> None:
        with self._lock:
            self.equity_curve.append((ts, equity))
