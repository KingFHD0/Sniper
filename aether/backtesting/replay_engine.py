"""
Tick replay engine.

Replays historical ticks through the same event bus the live system uses —
*bit-identical* logic between backtest and production. That is the only way
to trust backtest results.
"""

from __future__ import annotations

from collections.abc import Iterable

from aether.core.bus import EventBus
from aether.core.events import TickEvent
from aether.data.tick_buffer import Tick


class TickReplayEngine:
    def __init__(self, bus: EventBus) -> None:
        self.bus = bus

    async def replay(self, ticks: Iterable[Tick]) -> None:
        for t in ticks:
            await self.bus.publish(
                TickEvent(
                    source="replay",
                    payload={
                        "symbol": t.symbol, "price": t.price, "size": t.size,
                        "bid": t.bid, "ask": t.ask, "ts": t.timestamp,
                    },
                )
            )
