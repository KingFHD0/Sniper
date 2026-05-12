"""
Feed manager — multiplexes multiple market-data feeds, detects desync, and
self-heals disconnected WebSockets.

This skeleton exposes the contract; a concrete driver fills in `iter_ticks`.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from aether.drivers.base import MarketDataDriver
from aether.logs.logger import get_logger

from .tick_buffer import Tick


class FeedManager:
    """Resilient, reconnecting adapter around one or more market data drivers."""

    def __init__(
        self,
        drivers: list[MarketDataDriver],
        desync_threshold_ms: float = 500.0,
        reconnect_backoff: float = 0.5,
    ) -> None:
        self.drivers = drivers
        self.desync_threshold_ms = desync_threshold_ms
        self.reconnect_backoff = reconnect_backoff
        self.log = get_logger("feed_manager")

    async def stream(self) -> AsyncIterator[Tick]:
        """Interleave ticks from all drivers; reconnect on failure."""
        queues: list[asyncio.Queue[Tick]] = []
        for drv in self.drivers:
            q: asyncio.Queue[Tick] = asyncio.Queue(maxsize=10_000)
            queues.append(q)
            asyncio.create_task(self._pump(drv, q), name=f"feed:{drv.name}")

        while True:
            done, _ = await asyncio.wait(
                [asyncio.create_task(q.get()) for q in queues],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for t in done:
                yield t.result()

    async def _pump(self, driver: MarketDataDriver, q: asyncio.Queue[Tick]) -> None:
        backoff = self.reconnect_backoff
        while True:
            try:
                async for tick in driver.stream_ticks():
                    await q.put(tick)
                    backoff = self.reconnect_backoff
            except Exception as exc:  # noqa: BLE001
                self.log.warning("feed.reconnect", driver=driver.name, error=str(exc))
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30.0)
