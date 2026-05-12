"""
Multi-Market Engine.

Runs every enabled market in parallel on the same EventBus, tags each tick
and order with its originating market, and enforces a global capital budget
so no single venue can starve the others.

Design:
  - one MarketDataAgent per market (so feed failures isolate per venue)
  - one shared AlphaEngine / AIAgent / RiskAgent / ExecutionAgent across all
  - every event carries `market` in its payload for cross-market attribution
"""

from __future__ import annotations

from dataclasses import dataclass, field

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import CandleEvent, EventType, TickEvent
from aether.data.candle_aggregator import CandleAggregator
from aether.data.tick_buffer import TickBuffer
from aether.logs.logger import get_logger
from aether.markets.registry import ResolvedMarket


@dataclass(slots=True)
class _MarketDataWorker(Agent):
    """One feed worker per market. Tags every event with its market name."""

    resolved: ResolvedMarket = None  # type: ignore[assignment]
    intervals: list[str] = field(default_factory=lambda: ["1m", "5m"])
    buffer_size: int = 50_000

    def __init__(self, bus: EventBus, resolved: ResolvedMarket,
                 intervals: list[str], buffer_size: int) -> None:
        # Agent.__init__ sets .name from class attr; override per-market.
        type(self).name = f"data:{resolved.market.name}"
        super().__init__(bus)
        self.resolved = resolved
        self.intervals = intervals
        self.buffer_size = buffer_size
        self.buffer = TickBuffer(capacity=buffer_size)
        self.aggregator = CandleAggregator(intervals=intervals)

    async def run(self) -> None:
        market_name = self.resolved.market.name
        async for tick in self.resolved.driver.stream_ticks():
            self.buffer.append(tick)
            await self.bus.publish(TickEvent(
                source=market_name,
                payload={
                    "market": market_name,
                    "kind": self.resolved.market.kind.value,
                    "symbol": tick.symbol, "price": tick.price, "size": tick.size,
                    "bid": tick.bid, "ask": tick.ask, "ts": tick.timestamp,
                },
            ))
            for candle in self.aggregator.consume(tick):
                await self.bus.publish(CandleEvent(
                    source=market_name,
                    payload={
                        "market": market_name,
                        "kind": self.resolved.market.kind.value,
                        "symbol": candle.symbol, "interval": candle.interval,
                        "open": candle.open, "high": candle.high,
                        "low": candle.low, "close": candle.close,
                        "volume": candle.volume, "ts": candle.close_time,
                    },
                ))


class MultiMarketEngine:
    """Wraps many markets into a coherent set of supervised agents."""

    def __init__(self, bus: EventBus, markets: list[ResolvedMarket],
                 intervals: list[str] | None = None,
                 buffer_size: int = 50_000) -> None:
        self.bus = bus
        self.markets = markets
        self.intervals = intervals or ["1m", "5m"]
        self.buffer_size = buffer_size
        self.log = get_logger("multi_market")

    # ------------------------------------------------------------------ #
    def build_data_agents(self) -> list[_MarketDataWorker]:
        workers: list[_MarketDataWorker] = []
        for m in self.markets:
            worker = _MarketDataWorker(
                bus=self.bus, resolved=m,
                intervals=self.intervals, buffer_size=self.buffer_size,
            )
            self.log.info("multi_market.worker", market=m.market.describe())
            workers.append(worker)
        return workers

    # ------------------------------------------------------------------ #
    def driver_for(self, market_name: str):
        for m in self.markets:
            if m.market.name == market_name:
                return m.driver
        return None

    def capital_budget(self, total_equity: float) -> dict[str, float]:
        """Dollar budget per market based on capital_pct from config."""
        return {m.market.name: total_equity * m.market.capital_pct
                for m in self.markets}
