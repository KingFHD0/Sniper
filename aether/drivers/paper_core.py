"""
Paper-trading core — shared by every driver's `paper=True` path.

Realistic-enough tick generation and fill simulation for all venues. Each
driver wraps this with its own symbol universe and optional real-data feed.
"""

from __future__ import annotations

import asyncio
import math
import random
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from aether.data.tick_buffer import Tick
from aether.execution.orders import Order, OrderResult


@dataclass(slots=True)
class PaperMarketEngine:
    """Deterministic paper-market shared by every driver in paper mode."""

    symbols: tuple[str, ...]
    tick_interval: float = 0.1
    volatility: float = 0.0008
    drift: float = 0.0001
    seed: int = 42
    _rng: random.Random = field(init=False)
    _prices: dict[str, float] = field(init=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)
        self._prices = {
            s: float(hash(s) % 10_000 + 100) for s in self.symbols
        }

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        t0 = time.time()
        while True:
            for sym in self.symbols:
                sine = math.sin((time.time() - t0) / 30.0) * self.drift
                shock = self._rng.gauss(0.0, self.volatility)
                self._prices[sym] *= 1.0 + sine + shock
                price = max(self._prices[sym], 0.01)
                spread = max(price * 0.00005, 0.01)
                yield Tick(
                    symbol=sym,
                    price=price,
                    size=abs(self._rng.gauss(1.0, 0.3)),
                    bid=price - spread / 2,
                    ask=price + spread / 2,
                    timestamp=time.time(),
                )
            await asyncio.sleep(self.tick_interval)

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        base = self._prices.get(order.symbol, order.price or 0.0)
        if base <= 0:
            return OrderResult(id=uuid.uuid4().hex, accepted=False,
                               reason="no_price_available")
        slippage = base * 0.0002
        fill_price = base + slippage if order.side == "buy" else base - slippage
        return OrderResult(
            id=uuid.uuid4().hex,
            accepted=True,
            fill_price=fill_price,
            filled_qty=order.quantity,
            latency_ms=1.0,
        )

    async def cancel(self, order_id: str) -> None:  # noqa: ARG002
        return None
