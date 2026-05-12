"""
ExecutionAgent — consumes `OrderEvent`s (already risk-approved) and routes
them to the best venue, then emits `FillEvent` or `RejectEvent`.

Adaptive retry with exponential backoff; latency-aware; partial-fill safe.
"""

from __future__ import annotations

import asyncio
import time

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType, FillEvent, RejectEvent
from config.settings import ExecutionConfig

from .latency_monitor import LatencyMonitor
from .orders import Order
from .smart_router import SmartRouter


class ExecutionAgent(Agent):
    name = "execution"

    def __init__(self, bus: EventBus, router: SmartRouter, cfg: ExecutionConfig) -> None:
        super().__init__(bus)
        self.router = router
        self.cfg = cfg
        self.latency = LatencyMonitor(budget_ms=cfg.latency_budget_ms)

    async def run(self) -> None:
        async for ev in self.bus.stream(EventType.ORDER):
            payload = dict(ev.payload)
            market = payload.pop("market", "unknown")
            order = Order(**payload)
            asyncio.create_task(self._execute(order, market),
                                name=f"order:{order.client_id}")

    async def _execute(self, order: Order, market: str = "unknown") -> None:
        driver = self.router.select(order)
        attempt = 0
        backoff = self.cfg.retry_backoff_seconds

        while attempt < self.cfg.max_retries:
            attempt += 1
            t0 = time.perf_counter()
            try:
                result = await driver.place(order)
            except Exception as exc:  # noqa: BLE001
                self.log.warning("execution.error", attempt=attempt, error=str(exc))
                await asyncio.sleep(backoff)
                backoff *= 2
                continue

            elapsed = (time.perf_counter() - t0) * 1000.0
            self.latency.record(elapsed)
            self.router.latency_ms[driver.name] = elapsed

            if result.accepted:
                await self.bus.publish(
                    FillEvent(
                        source=self.name,
                        payload={
                            "market": market,
                            "order_id": result.id,
                            "client_id": order.client_id,
                            "symbol": order.symbol,
                            "side": order.side,
                            "qty": result.filled_qty,
                            "price": result.fill_price,
                            "latency_ms": elapsed,
                            "strategy": order.strategy,
                        },
                    )
                )
                return

            await asyncio.sleep(backoff)
            backoff *= 2

        await self.bus.publish(
            RejectEvent(
                source=self.name,
                payload={
                    "market": market,
                    "client_id": order.client_id,
                    "symbol": order.symbol,
                    "reason": "max_retries_exceeded",
                },
            )
        )
