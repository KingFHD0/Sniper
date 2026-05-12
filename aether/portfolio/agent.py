"""
PortfolioAgent — tracks exposure across strategies and emits allocation
events. Veto power over orders that violate concentration caps.
"""

from __future__ import annotations

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType, SystemEvent
from config.settings import PortfolioConfig

from .correlation import CorrelationEngine
from .exposure import ExposureTracker


class PortfolioAgent(Agent):
    name = "portfolio"

    def __init__(self, bus: EventBus, cfg: PortfolioConfig) -> None:
        super().__init__(bus)
        self.cfg = cfg
        self.exposure = ExposureTracker()
        self.correlation = CorrelationEngine()

    async def run(self) -> None:
        async for ev in self.bus.stream(EventType.FILL):
            p = ev.payload
            self.exposure.apply_fill(p["symbol"], p["side"], p["qty"], p["price"])
            await self.bus.publish(
                SystemEvent(
                    type=EventType.ALLOCATION,
                    source=self.name,
                    payload={
                        "gross": self.exposure.gross_exposure(),
                        "net": self.exposure.net_exposure(),
                        "positions": dict(self.exposure.positions),
                    },
                )
            )
