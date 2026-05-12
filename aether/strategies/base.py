"""Strategy protocol. Strategies are pure functions of market state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(slots=True, frozen=True)
class StrategySignal:
    symbol: str
    side: str                      # buy | sell | flat
    confidence: float              # 0..1
    strategy: str
    features: dict[str, float]


@runtime_checkable
class Strategy(Protocol):
    name: str
    def on_candle(self, candle: dict) -> StrategySignal | None: ...
