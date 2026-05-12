"""
Multi-Market launcher — trade crypto + forex + gold + stocks in one process.

Reads `config/aether.yaml` → resolves each enabled market to its driver →
spawns one MarketDataAgent per market on the shared EventBus → runs one
AlphaEngine, AIAgent, RiskAgent (with CrossMarketRisk), PortfolioAgent,
ExecutionAgent, MonitoringAgent and RecoveryAgent across all of them.

By default everything runs in PAPER mode. To go live in a specific market:
  1. fill that venue's credentials in `.env`
  2. install the SDK: `pip install -e '.[binance]'`  (or bybit/mt5/alpaca)
  3. set `paper: false` for that market in `config/aether.yaml`
"""

from __future__ import annotations

import asyncio

from aether.ai.agent import AIAgent
from aether.core.bus import EventBus
from aether.core.orchestrator import Orchestrator
from aether.drivers import alpaca as alpaca_drv
from aether.drivers import binance as binance_drv
from aether.drivers import bybit as bybit_drv
from aether.drivers import mt5 as mt5_drv
from aether.execution.agent import ExecutionAgent
from aether.execution.smart_router import SmartRouter
from aether.logs.logger import configure_logging, get_logger
from aether.markets.multi_market import MultiMarketEngine
from aether.markets.registry import MarketRegistry
from aether.monitoring.agent import MonitoringAgent
from aether.monitoring.alerts import build_default_router
from aether.monitoring.observability import ObservabilityAgent
from aether.monitoring.prometheus import MetricRegistry, PrometheusExporter
from aether.monitoring.telemetry import TelemetryStore
from aether.portfolio.agent import PortfolioAgent
from aether.recovery.agent import RecoveryAgent
from aether.risk.agent import RiskAgent
from aether.risk.cross_market import CrossMarketRisk
from aether.security.vault import SecurityVault
from aether.strategies.alpha_engine import AlphaEngine
from aether.strategies.ensemble import EnsembleStrategy
from aether.strategies.order_flow import OrderFlowStrategy
from aether.strategies.samples import MomentumStrategy
from aether.strategies.volume_profile import VolumeProfileStrategy
from config.settings import get_settings


async def main() -> None:
    configure_logging()
    log = get_logger("boot")
    settings = get_settings()

    # -------- Security: load credentials into the vault once, never env leaks --------
    vault = SecurityVault()
    vault.load_from_env([
        "BINANCE_API_KEY", "BINANCE_API_SECRET", "BINANCE_TESTNET",
        "BYBIT_API_KEY", "BYBIT_API_SECRET", "BYBIT_TESTNET",
        "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER", "MT5_PATH",
        "ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_HOSTED",
    ])
    def credentials_provider() -> dict:
        return {k: vault.get(k) for k in (
            "BINANCE_API_KEY", "BINANCE_API_SECRET", "BINANCE_TESTNET",
            "BYBIT_API_KEY", "BYBIT_API_SECRET", "BYBIT_TESTNET",
            "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER", "MT5_PATH",
            "ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_HOSTED",
        ) if vault.get(k) is not None}

    # -------- Drivers: register every supported venue --------
    registry = MarketRegistry()
    registry.register_driver("binance", binance_drv.factory)
    registry.register_driver("bybit", bybit_drv.factory)
    registry.register_driver("mt5", mt5_drv.factory)
    registry.register_driver("alpaca", alpaca_drv.factory)

    market_entries = [m.model_dump() for m in settings.markets]
    resolved = registry.build(market_entries, credentials_provider)
    if not resolved:
        log.error("boot.no_markets_enabled")
        return
    for m in resolved:
        log.info("boot.market", market=m.market.describe())

    # -------- Core bus and multi-market engine --------
    bus = EventBus(queue_size=settings.bus.queue_size)
    mm = MultiMarketEngine(bus=bus, markets=resolved,
                           intervals=settings.data.candle_intervals,
                           buffer_size=settings.data.buffer_size)
    data_workers = mm.build_data_agents()

    # Equity provider — in production this is the reconciled account value.
    equity_state = {"value": settings.initial_equity}
    def equity_provider() -> float:
        return equity_state["value"]

    # -------- Cross-market risk budgets --------
    cross = CrossMarketRisk(
        global_gross_cap=settings.risk.global_gross_cap,
        correlation_groups=settings.correlation_groups,
        group_cap_pct=settings.risk.correlation_group_cap_pct,
    )
    cross.set_budgets(
        equity=equity_state["value"],
        allocations={m.market.name: m.market.capital_pct for m in resolved},
    )

    # -------- Strategy / AI / Risk / Portfolio / Execution / Monitoring --------
    # The brain: a weighted ensemble of 3 complementary alphas.
    ensemble = EnsembleStrategy(
        strategies=[
            MomentumStrategy(),
            OrderFlowStrategy(),
            VolumeProfileStrategy(),
        ],
        min_votes_agree=1,
    )
    alpha = AlphaEngine(bus, strategies=[ensemble])
    ai = AIAgent(bus)
    risk = RiskAgent(bus, settings.risk, equity_provider=equity_provider,
                     cross_market=cross)
    portfolio = PortfolioAgent(bus, settings.portfolio)

    router = SmartRouter(drivers=[m.driver for m in resolved])
    execution = ExecutionAgent(bus, router, settings.execution)

    telemetry = TelemetryStore()
    monitoring = MonitoringAgent(bus, telemetry)

    # -------- Observability: Prometheus + Alerts (Telegram if configured) --------
    metrics = MetricRegistry()
    exporter = PrometheusExporter(store=telemetry, registry=metrics)
    await exporter.start(port=9090)
    alert_router = build_default_router()
    observability = ObservabilityAgent(bus, registry=metrics, router=alert_router)

    agents = [*data_workers, alpha, ai, risk, portfolio, execution,
              monitoring, observability]
    recovery = RecoveryAgent(bus, settings.recovery, agents=agents)

    orchestrator = Orchestrator(bus=bus)
    for a in agents + [recovery]:
        orchestrator.register(a)

    log.info("boot.ready", markets=len(resolved),
             paper=all(m.market.paper for m in resolved),
             equity=equity_state["value"],
             prometheus="http://0.0.0.0:9090/metrics")
    await orchestrator.run_forever()


if __name__ == "__main__":
    asyncio.run(main())
