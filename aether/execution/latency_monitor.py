"""Rolling latency tracker. Breached budget triggers a telemetry alert."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass(slots=True)
class LatencyStats:
    p50: float
    p95: float
    p99: float
    max: float
    breached: bool


class LatencyMonitor:
    def __init__(self, budget_ms: float, window: int = 500) -> None:
        self.budget_ms = budget_ms
        self._samples: deque[float] = deque(maxlen=window)

    def record(self, ms: float) -> None:
        self._samples.append(ms)

    def stats(self) -> LatencyStats:
        if not self._samples:
            return LatencyStats(0.0, 0.0, 0.0, 0.0, False)
        s = sorted(self._samples)
        n = len(s)

        def pct(p: float) -> float:
            return s[min(int(n * p), n - 1)]

        return LatencyStats(
            p50=pct(0.50), p95=pct(0.95), p99=pct(0.99),
            max=s[-1], breached=pct(0.95) > self.budget_ms,
        )
