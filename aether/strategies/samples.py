"""
Baseline reference strategy.

Not meant to be profitable in isolation — it exercises the signal flow so
the scaffold runs end-to-end. Real alpha lives in subclasses.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .base import StrategySignal


@dataclass(slots=True)
class MomentumStrategy:
    name: str = "momentum"
    window: int = 20
    _closes: dict[str, deque[float]] = field(default_factory=dict)

    def on_candle(self, candle: dict) -> StrategySignal | None:
        sym = candle["symbol"]
        buf = self._closes.setdefault(sym, deque(maxlen=self.window))
        buf.append(float(candle["close"]))
        if len(buf) < self.window:
            return None
        change = (buf[-1] / buf[0]) - 1.0
        if abs(change) < 0.001:
            return None
        side = "buy" if change > 0 else "sell"
        confidence = min(0.9, abs(change) * 50.0)
        return StrategySignal(
            symbol=sym,
            side=side,
            confidence=confidence,
            strategy=self.name,
            features={"momentum": change},
        )
