"""
PortfolioAgent — tracks exposure across strategies and emits allocation
events. Also owns the TradeLedger which records every closed round-trip
for performance attribution.
"""

from __future__ import annotations

from pathlib import Path

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType, SystemEvent
from config.settings import PortfolioConfig

from .correlation import CorrelationEngine
from .exposure import ExposureTracker
from .ledger import TradeLedger


class PortfolioAgent(Agent):
    name = "portfolio"

    def __init__(self, bus: EventBus, cfg: PortfolioConfig,
                 ledger_path: str | Path = "state/trades.csv") -> None:
        super().__init__(bus)
        self.cfg = cfg
        self.exposure = ExposureTracker()
        self.correlation = CorrelationEngine()
        self.ledger = TradeLedger(storage_path=Path(ledger_path))

    async def run(self) -> None:
        async for ev in self.bus.stream(EventType.FILL):
            p = ev.payload
            self.exposure.apply_fill(p["symbol"], p["side"], p["qty"], p["price"])

            # Memory layer: record fill + auto-detect closed round-trips
            closed = self.ledger.record_fill(
                market=p.get("market", "unknown"),
                symbol=p["symbol"],
                side=p["side"],
                qty=float(p["qty"]),
                price=float(p["price"]),
                strategy=p.get("strategy", "default"),
            )
            for rec in closed:
                self.log.info("trade.closed", market=rec.market,
                              symbol=rec.symbol, side=rec.side,
                              pnl=round(rec.pnl, 4),
                              pnl_pct=round(rec.pnl_pct * 100, 3),
                              strategy=rec.strategy)

            await self.bus.publish(
                SystemEvent(
                    type=EventType.ALLOCATION,
                    source=self.name,
                    payload={
                        "gross": self.exposure.gross_exposure(),
                        "net": self.exposure.net_exposure(),
                        "positions": dict(self.exposure.positions),
                        "realized_pnl": self.ledger.total_pnl(),
                        "trades": len(self.ledger.trades),
                    },
                )
            )
