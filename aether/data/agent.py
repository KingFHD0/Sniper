"""
MarketDataAgent — the only producer of `TickEvent` and `CandleEvent`.
"""

from __future__ import annotations

from typing import Any

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import CandleEvent, EventType, TickEvent
from config.settings import DataConfig

from .candle_aggregator import CandleAggregator
from .feed_manager import FeedManager
from .tick_buffer import TickBuffer


class MarketDataAgent(Agent):
    name = "market_data"

    def __init__(self, bus: EventBus, feeds: FeedManager, cfg: DataConfig) -> None:
        super().__init__(bus)
        self.feeds = feeds
        self.cfg = cfg
        self.buffer = TickBuffer(capacity=cfg.buffer_size)
        self.aggregator = CandleAggregator(intervals=cfg.candle_intervals)

    async def run(self) -> None:
        async for tick in self.feeds.stream():
            self.buffer.append(tick)
            await self.bus.publish(
                TickEvent(
                    source=self.name,
                    payload={
                        "symbol": tick.symbol, "price": tick.price, "size": tick.size,
                        "bid": tick.bid, "ask": tick.ask, "ts": tick.timestamp,
                    },
                )
            )
            for candle in self.aggregator.consume(tick):
                await self.bus.publish(
                    CandleEvent(
                        source=self.name,
                        payload={
                            "symbol": candle.symbol, "interval": candle.interval,
                            "open": candle.open, "high": candle.high,
                            "low": candle.low, "close": candle.close,
                            "volume": candle.volume, "ts": candle.close_time,
                        },
                    )
                )

    async def snapshot(self) -> dict[str, Any]:
        latest = self.buffer.latest()
        return {"latest_tick_ts": latest.timestamp if latest else None}
