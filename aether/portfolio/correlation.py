"""
Rolling correlation matrix across tracked symbols.

Used by the Portfolio Agent to refuse over-concentrated exposure in
correlated assets.
"""

from __future__ import annotations

from collections import defaultdict, deque

import numpy as np


class CorrelationEngine:
    def __init__(self, window: int = 256) -> None:
        self.window = window
        self._returns: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=window))
        self._last_price: dict[str, float] = {}

    def update(self, symbol: str, price: float) -> None:
        last = self._last_price.get(symbol)
        if last is not None and last > 0:
            self._returns[symbol].append(price / last - 1.0)
        self._last_price[symbol] = price

    def matrix(self) -> tuple[list[str], np.ndarray]:
        symbols = [s for s, r in self._returns.items() if len(r) >= 30]
        if len(symbols) < 2:
            return symbols, np.eye(len(symbols))
        n = min(len(r) for s, r in self._returns.items() if s in symbols)
        data = np.array([list(self._returns[s])[-n:] for s in symbols])
        return symbols, np.corrcoef(data)
