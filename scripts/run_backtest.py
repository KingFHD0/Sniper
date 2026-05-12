"""
Backtest entrypoint.

Replays synthetic ticks through the same event bus the live system uses and
prints the institutional performance report. Historical tick ingestion lives
behind the same `MarketDataDriver` interface.
"""

from __future__ import annotations

import asyncio
import random
import time

from aether.ai.agent import AIAgent
from aether.backtesting.performance import compute_report
from aether.core.bus import EventBus
from aether.data.agent import MarketDataAgent
from aether.data.feed_manager import FeedManager
from aether.drivers.simulated import SimulatedDriver
from aether.execution.agent import ExecutionAgent
from aether.execution.smart_router import SmartRouter
from aether.logs.logger import configure_logging, get_logger
from aether.monitoring.agent import MonitoringAgent
from aether.monitoring.telemetry import TelemetryStore
from aether.portfolio.agent import PortfolioAgent
from aether.risk.agent import RiskAgent
from aether.strategies.alpha_engine import AlphaEngine
from aether.strategies.samples import MomentumStrategy
from config.settings import get_settings


async def main(seconds: float = 8.0) -> None:
    configure_logging()
    log = get_logger("backtest")
    settings = get_settings()
    bus = EventBus(queue_size=settings.bus.queue_size)

    driver = SimulatedDriver(seed=random.randint(0, 10_000))
    feeds = FeedManager([driver])
    router = SmartRouter(drivers=[driver])

    equity = 100_000.0
    data_agent = MarketDataAgent(bus, feeds, settings.data)
    alpha = AlphaEngine(bus, strategies=[MomentumStrategy()])
    ai = AIAgent(bus)
    risk = RiskAgent(bus, settings.risk, equity_provider=lambda: equity)
    portfolio = PortfolioAgent(bus, settings.portfolio)
    execution = ExecutionAgent(bus, router, settings.execution)
    telemetry = TelemetryStore()
    monitoring = MonitoringAgent(bus, telemetry)

    for a in (data_agent, alpha, ai, risk, portfolio, execution, monitoring):
        await a.start()

    log.info("backtest.run", seconds=seconds)
    await asyncio.sleep(seconds)

    for a in (data_agent, alpha, ai, risk, portfolio, execution, monitoring):
        await a.stop()

    equity_curve = [p[1] for p in telemetry.equity_curve] or [equity, equity]
    trades = [f.get("qty", 0.0) * 0.0001 for f in telemetry.fills]
    report = compute_report(equity_curve, trades)
    log.info("backtest.complete", report=report.__dict__,
             fills=len(telemetry.fills), elapsed_s=seconds,
             bus_dropped=bus.dropped_events)


if __name__ == "__main__":
    asyncio.run(main())
