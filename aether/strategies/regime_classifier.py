"""
Regime classifier.

Emits discrete regime labels consumed by the Alpha Engine to adapt entry
aggressiveness, stop distance, and trade frequency. This skeleton ships a
volatility/momentum heuristic; the interface is stable for a learned model.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum


class MarketRegime(str, Enum):
    TRENDING_BULL = "trending_bull"
    TRENDING_BEAR = "trending_bear"
    RANGING = "ranging"
    HIGH_VOL = "high_vol"
    LOW_LIQUIDITY = "low_liquidity"
    NEWS_UNSTABLE = "news_unstable"


@dataclass(slots=True)
class RegimeClassifier:
    window: int = 128
    _closes: deque[float] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        self._closes = deque(maxlen=self.window)

    def classify(self, close: float) -> MarketRegime:
        self._closes.append(close)
        if len(self._closes) < 20:
            return MarketRegime.RANGING

        returns = [
            (self._closes[i] / self._closes[i - 1]) - 1.0
            for i in range(1, len(self._closes))
        ]
        mean = sum(returns) / len(returns)
        var = sum((r - mean) ** 2 for r in returns) / len(returns)
        vol = var ** 0.5
        drift = mean

        if vol > 0.01:
            return MarketRegime.HIGH_VOL
        if drift > 0.0005:
            return MarketRegime.TRENDING_BULL
        if drift < -0.0005:
            return MarketRegime.TRENDING_BEAR
        return MarketRegime.RANGING
