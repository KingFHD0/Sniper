"""
MonitoringAgent — aggregates cross-system telemetry and feeds the UI.

Subscribes to all relevant topics and stamps the `TelemetryStore`. The UI is
a pure reader of this store — it never reaches into the event bus directly.
"""

from __future__ import annotations

import asyncio
import time

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType

from .telemetry import TelemetryStore


class MonitoringAgent(Agent):
    name = "monitoring"

    def __init__(self, bus: EventBus, telemetry: TelemetryStore) -> None:
        super().__init__(bus)
        self.telemetry = telemetry

    async def run(self) -> None:
        regime_sub = await self.bus.subscribe(EventType.REGIME)
        fill_sub = await self.bus.subscribe(EventType.FILL)
        alloc_sub = await self.bus.subscribe(EventType.ALLOCATION)

        async def drain_regime() -> None:
            while True:
                ev = await regime_sub.queue.get()
                self.telemetry.regime = ev.payload.get("regime", "ranging")

        async def drain_fill() -> None:
            while True:
                ev = await fill_sub.queue.get()
                self.telemetry.record_fill(ev.payload)
                self.telemetry.push_equity(time.time(), self._synthetic_equity())

        async def drain_alloc() -> None:
            while True:
                ev = await alloc_sub.queue.get()
                self.telemetry.gross_exposure = float(ev.payload.get("gross", 0.0))

        await asyncio.gather(drain_regime(), drain_fill(), drain_alloc())

    def _synthetic_equity(self) -> float:
        """Placeholder — real equity comes from the broker reconciliation feed."""
        if not self.telemetry.equity_curve:
            return 100_000.0
        return self.telemetry.equity_curve[-1][1] + 1.0
