"""
Boot the full AETHER-OMNI stack.

Wires every agent to the shared EventBus, registers them with the
Orchestrator, and runs forever. In paper mode it uses the SimulatedDriver;
in live mode it loads the venue driver referenced in `aether.yaml`.
"""

from __future__ import annotations

import asyncio

from aether.ai.agent import AIAgent
from aether.core.bus import EventBus
from aether.core.orchestrator import Orchestrator
from aether.data.agent import MarketDataAgent
from aether.data.feed_manager import FeedManager
from aether.drivers.simulated import SimulatedDriver
from aether.execution.agent import ExecutionAgent
from aether.execution.smart_router import SmartRouter
from aether.logs.logger import configure_logging, get_logger
from aether.monitoring.agent import MonitoringAgent
from aether.monitoring.telemetry import TelemetryStore
from aether.portfolio.agent import PortfolioAgent
from aether.recovery.agent import RecoveryAgent
from aether.risk.agent import RiskAgent
from aether.strategies.alpha_engine import AlphaEngine
from aether.strategies.samples import MomentumStrategy
from config.settings import get_settings


async def main() -> None:
    configure_logging()
    log = get_logger("boot")
    settings = get_settings()
    log.info("boot", env=settings.env, mode=settings.mode)

    bus = EventBus(queue_size=settings.bus.queue_size)

    # Drivers — swap by config. SimulatedDriver for paper/dev.
    driver = SimulatedDriver()

    feeds = FeedManager([driver], desync_threshold_ms=settings.data.desync_threshold_ms)
    router = SmartRouter(drivers=[driver])

    # Equity provider — in production, wire to broker account feed.
    equity_state = {"value": 100_000.0}
    def equity_provider() -> float:
        return equity_state["value"]

    # Agents
    data_agent = MarketDataAgent(bus, feeds, settings.data)
    alpha = AlphaEngine(bus, strategies=[MomentumStrategy()])
    ai = AIAgent(bus)
    risk = RiskAgent(bus, settings.risk, equity_provider=equity_provider)
    portfolio = PortfolioAgent(bus, settings.portfolio)
    execution = ExecutionAgent(bus, router, settings.execution)
    telemetry = TelemetryStore()
    monitoring = MonitoringAgent(bus, telemetry)

    recovery = RecoveryAgent(bus, settings.recovery,
                             agents=[data_agent, alpha, ai, risk,
                                     portfolio, execution, monitoring])

    orchestrator = Orchestrator(bus=bus)
    for agent in (data_agent, alpha, ai, risk, portfolio, execution,
                  monitoring, recovery):
        orchestrator.register(agent)

    await orchestrator.run_forever()


if __name__ == "__main__":
    asyncio.run(main())
