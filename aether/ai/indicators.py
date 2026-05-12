"""
Streaming technical indicators.

Every indicator here is stateful and O(1) per update — designed for the
hot path. No windowed recomputation, no pandas allocations. Drop-in
inside `FeaturePipeline` and strategies.

All indicators expose the same contract:
    ind.update(value) -> current reading (float) or None while warming up
    ind.value         -> last reading without mutation
    ind.ready         -> has enough history to emit a valid value
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field


# --------------------------------------------------------------------------- #
@dataclass
class EMA:
    """Exponential moving average. Memory-cheap, classic."""

    period: int
    value: float = 0.0
    _alpha: float = 0.0
    _initialized: bool = False

    def __post_init__(self) -> None:
        self._alpha = 2.0 / (self.period + 1.0)

    def update(self, x: float) -> float:
        if not self._initialized:
            self.value = float(x)
            self._initialized = True
            return self.value
        self.value = self._alpha * x + (1.0 - self._alpha) * self.value
        return self.value

    @property
    def ready(self) -> bool:
        return self._initialized


# --------------------------------------------------------------------------- #
@dataclass
class RSI:
    """Wilder's RSI. Momentum oscillator in [0, 100]."""

    period: int = 14
    _prev: float | None = None
    _avg_gain: float = 0.0
    _avg_loss: float = 0.0
    _n: int = 0
    value: float = 50.0

    def update(self, price: float) -> float:
        if self._prev is None:
            self._prev = price
            return self.value
        change = price - self._prev
        gain = max(change, 0.0)
        loss = max(-change, 0.0)
        self._prev = price
        self._n += 1

        if self._n <= self.period:
            self._avg_gain += gain / self.period
            self._avg_loss += loss / self.period
        else:
            self._avg_gain = (self._avg_gain * (self.period - 1) + gain) / self.period
            self._avg_loss = (self._avg_loss * (self.period - 1) + loss) / self.period

        if self._avg_loss == 0:
            self.value = 100.0
        else:
            rs = self._avg_gain / self._avg_loss
            self.value = 100.0 - (100.0 / (1.0 + rs))
        return self.value

    @property
    def ready(self) -> bool:
        return self._n >= self.period


# --------------------------------------------------------------------------- #
@dataclass
class ATR:
    """Average True Range. Volatility in price units."""

    period: int = 14
    _prev_close: float | None = None
    _tr_sum: float = 0.0
    _n: int = 0
    value: float = 0.0

    def update(self, high: float, low: float, close: float) -> float:
        if self._prev_close is None:
            tr = high - low
        else:
            tr = max(high - low, abs(high - self._prev_close),
                     abs(low - self._prev_close))
        self._prev_close = close
        self._n += 1

        if self._n <= self.period:
            self._tr_sum += tr
            self.value = self._tr_sum / self._n
        else:
            self.value = (self.value * (self.period - 1) + tr) / self.period
        return self.value

    @property
    def ready(self) -> bool:
        return self._n >= self.period


# --------------------------------------------------------------------------- #
@dataclass
class BollingerBands:
    """Bollinger Bands — mean and ±k·σ envelope."""

    period: int = 20
    k: float = 2.0
    _buf: deque[float] = field(default_factory=lambda: deque(maxlen=20))
    mean: float = 0.0
    upper: float = 0.0
    lower: float = 0.0
    width: float = 0.0     # normalized band width (volatility signal)

    def __post_init__(self) -> None:
        self._buf = deque(maxlen=self.period)

    def update(self, price: float) -> float:
        self._buf.append(price)
        n = len(self._buf)
        if n < 2:
            self.mean = self.upper = self.lower = price
            self.width = 0.0
            return self.mean
        m = sum(self._buf) / n
        var = sum((x - m) ** 2 for x in self._buf) / n
        sd = math.sqrt(var)
        self.mean = m
        self.upper = m + self.k * sd
        self.lower = m - self.k * sd
        self.width = (2 * self.k * sd) / (m if m else 1.0)
        return self.mean

    @property
    def ready(self) -> bool:
        return len(self._buf) >= self.period

    def percent_b(self, price: float) -> float:
        """%B — position within the bands in [0, 1] roughly."""
        rng = self.upper - self.lower
        return (price - self.lower) / rng if rng > 0 else 0.5


# --------------------------------------------------------------------------- #
@dataclass
class VWAP:
    """Session VWAP. Reset externally when session rolls over."""

    _cum_pv: float = 0.0
    _cum_v: float = 0.0
    value: float = 0.0

    def update(self, price: float, volume: float) -> float:
        self._cum_pv += price * volume
        self._cum_v += volume
        self.value = self._cum_pv / self._cum_v if self._cum_v > 0 else price
        return self.value

    def reset(self) -> None:
        self._cum_pv = 0.0
        self._cum_v = 0.0
        self.value = 0.0

    @property
    def ready(self) -> bool:
        return self._cum_v > 0


# --------------------------------------------------------------------------- #
@dataclass
class MACD:
    """MACD = EMA(fast) - EMA(slow), with signal line."""

    fast: int = 12
    slow: int = 26
    signal: int = 9
    _fast: EMA = field(init=False)
    _slow: EMA = field(init=False)
    _sig: EMA = field(init=False)
    macd: float = 0.0
    signal_value: float = 0.0
    histogram: float = 0.0

    def __post_init__(self) -> None:
        self._fast = EMA(period=self.fast)
        self._slow = EMA(period=self.slow)
        self._sig = EMA(period=self.signal)

    def update(self, price: float) -> float:
        f = self._fast.update(price)
        s = self._slow.update(price)
        self.macd = f - s
        self.signal_value = self._sig.update(self.macd)
        self.histogram = self.macd - self.signal_value
        return self.macd

    @property
    def ready(self) -> bool:
        return self._slow.ready and self._sig.ready


# --------------------------------------------------------------------------- #
@dataclass
class RollingStats:
    """Rolling mean and standard deviation over a fixed window."""

    period: int = 50
    _buf: deque[float] = field(default_factory=deque)
    mean: float = 0.0
    std: float = 0.0

    def __post_init__(self) -> None:
        self._buf = deque(maxlen=self.period)

    def update(self, x: float) -> tuple[float, float]:
        self._buf.append(x)
        n = len(self._buf)
        self.mean = sum(self._buf) / n
        var = sum((v - self.mean) ** 2 for v in self._buf) / n
        self.std = math.sqrt(var)
        return self.mean, self.std

    @property
    def ready(self) -> bool:
        return len(self._buf) >= self.period
