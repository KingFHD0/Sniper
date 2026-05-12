"""
Simulated driver — a deterministic pseudo-market used for backtesting,
paper-trading, and UI dry-runs. Production drivers live beside this file.
"""

from __future__ import annotations

import asyncio
import math
import random
import time
import uuid
from collections.abc import AsyncIterator

from aether.data.tick_buffer import Tick
from aether.execution.orders import Order, OrderResult


class SimulatedDriver:
    """Deterministic synthetic tick generator + trivial fill simulator."""

    name = "simulated"

    def __init__(self, symbols: list[str] | None = None, seed: int = 42) -> None:
        self.symbols = symbols or ["BTCUSDT", "ETHUSDT", "XAUUSD"]
        self._rng = random.Random(seed)
        self._prices: dict[str, float] = {s: 100.0 * (i + 1) for i, s in enumerate(self.symbols)}

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        t0 = time.time()
        while True:
            for sym in self.symbols:
                drift = math.sin((time.time() - t0) / 20.0) * 0.001
                shock = self._rng.gauss(0.0, 0.0008)
                self._prices[sym] *= 1.0 + drift + shock
                price = self._prices[sym]
                spread = max(price * 0.00005, 0.01)
                yield Tick(
                    symbol=sym,
                    price=price,
                    size=abs(self._rng.gauss(1.0, 0.3)),
                    bid=price - spread / 2,
                    ask=price + spread / 2,
                    timestamp=time.time(),
                )
            await asyncio.sleep(0.05)

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        # Immediate paper fill at last known price with simulated slippage.
        base = self._prices.get(order.symbol, order.price or 0.0)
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
