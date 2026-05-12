"""
Historical replay driver.

Reads stored bars from HistoryStore and replays them back through the
standard `MarketDataDriver` / `ExecutionDriver` interfaces. Backtests use
EXACTLY the same pipeline the live system uses — this is the only way to
trust backtest results.

Execution in replay mode is immediate & deterministic at the close of each
bar (open/close slippage simulation is handled by backtesting.performance).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from aether.data.history_store import HistoryStore
from aether.data.tick_buffer import Tick
from aether.execution.orders import Order, OrderResult
from aether.markets.market import Market


@dataclass
class HistoricalDriver:
    """
    Replay the recorded history for the assigned market at accelerated speed.

    `speed`:  1.0 = realtime, 0.0 = as-fast-as-possible (no sleep).
    `interval`: which stored interval to replay ("1m", "5m", "1h", etc).
    """

    market: Market
    store: HistoryStore
    interval: str = "1m"
    speed: float = 0.0
    venue: str = "binance"
    name: str = "historical"
    _last_prices: dict[str, float] = field(default_factory=dict)

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        """
        Stream bars as synthetic ticks. Each bar produces four ticks
        (open, high, low, close) so strategies see realistic intra-bar range.
        """
        # Interleave bars from every symbol chronologically.
        all_bars: list[tuple[str, float, float, float, float, float, float]] = []
        for sym in self.market.symbols:
            for b in self.store.read(self.venue, sym, self.interval):
                all_bars.append((sym, b.ts, b.open, b.high, b.low, b.close, b.volume))
        all_bars.sort(key=lambda row: row[1])       # chronological

        prev_ts: float | None = None
        for sym, ts, o, h, l, c, v in all_bars:
            # Optional realtime throttle
            if self.speed > 0.0 and prev_ts is not None:
                gap = max(0.0, (ts - prev_ts) * self.speed)
                if gap > 0:
                    await asyncio.sleep(min(gap, 1.0))
            prev_ts = ts

            spread = max(c * 0.00005, 1e-6)
            vol_per_tick = v / 4.0 if v > 0 else 0.0
            # Emit open, high, low, close as a four-point surrogate tape
            for price in (o, h, l, c):
                self._last_prices[sym] = price
                yield Tick(
                    symbol=sym, price=price, size=vol_per_tick,
                    bid=price - spread / 2, ask=price + spread / 2,
                    timestamp=ts,
                )

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        """
        Simulated fill at last-observed price plus a small deterministic
        slippage. Good enough for backtest-realism; advanced slippage
        models live in `aether.backtesting.performance`.
        """
        base = self._last_prices.get(order.symbol, order.price or 0.0)
        if base <= 0:
            return OrderResult(id=uuid.uuid4().hex, accepted=False,
                               reason="no_historical_price")
        slippage = base * 0.0002
        fill_price = base + slippage if order.side == "buy" else base - slippage
        return OrderResult(
            id=uuid.uuid4().hex,
            accepted=True,
            fill_price=fill_price,
            filled_qty=order.quantity,
            latency_ms=0.0,
        )

    async def cancel(self, order_id: str) -> None:  # noqa: ARG002
        return None


def factory(market: Market, credentials_provider) -> HistoricalDriver:
    """
    Factory that takes the standard (market, credentials_provider) signature
    used by MarketRegistry. The history store root and interval are read
    from optional `market.tags`:

        tags: ["venue=binance", "interval=1h", "speed=0"]
    """
    venue = "binance"
    interval = "1m"
    speed = 0.0
    for tag in market.tags:
        if tag.startswith("venue="):
            venue = tag.split("=", 1)[1]
        elif tag.startswith("interval="):
            interval = tag.split("=", 1)[1]
        elif tag.startswith("speed="):
            try:
                speed = float(tag.split("=", 1)[1])
            except ValueError:
                pass
    return HistoricalDriver(
        market=market,
        store=HistoryStore(),
        interval=interval,
        speed=speed,
        venue=venue,
    )
