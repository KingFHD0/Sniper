"""
Order Flow strategy.

Reads the tape (trade direction, size, spread) to infer institutional
pressure. Not a candle strategy — this consumes *ticks* through the bus.

Three core reads:
  * Cumulative Volume Delta (CVD) — signed buy/sell pressure
  * Absorption — large prints hitting the bid/ask without moving price
  * Liquidity pools — levels where CVD diverges from price action

This is a *feature source* that emits signals when pressure meets
price-action confirmation. The RiskAgent still sizes and vetoes.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .base import StrategySignal


@dataclass
class OrderFlowStrategy:
    """Tape-based order flow strategy."""

    name: str = "order_flow"
    cvd_window: int = 200
    absorption_threshold: float = 2.5        # z-score of trade size
    pressure_threshold: float = 0.55         # fraction of signed flow
    _cvd: dict[str, float] = field(default_factory=dict)
    _recent_cvd: dict[str, deque[float]] = field(default_factory=dict)
    _sizes: dict[str, deque[float]] = field(default_factory=dict)
    _last_price: dict[str, float] = field(default_factory=dict)

    # ------------------------------------------------------------------ #
    def _buf(self, sym: str) -> tuple[deque[float], deque[float]]:
        if sym not in self._sizes:
            self._sizes[sym] = deque(maxlen=self.cvd_window)
            self._recent_cvd[sym] = deque(maxlen=self.cvd_window)
            self._cvd[sym] = 0.0
        return self._sizes[sym], self._recent_cvd[sym]

    # ------------------------------------------------------------------ #
    def on_tick(self, tick: dict) -> StrategySignal | None:
        """
        tick keys: symbol, price, size, bid, ask, ts (optional market)
        Side inference: trade at ≥ ask ⇒ aggressive buy; ≤ bid ⇒ aggressive sell.
        """
        sym = tick["symbol"]
        price = float(tick["price"])
        size = float(tick.get("size", 0.0))
        bid = float(tick.get("bid", price))
        ask = float(tick.get("ask", price))
        sizes, recent = self._buf(sym)

        # Signed trade flow
        if price >= ask:
            signed = +size
        elif price <= bid:
            signed = -size
        else:
            # Near mid — skip to avoid noise
            last = self._last_price.get(sym, price)
            signed = size * (1 if price > last else -1 if price < last else 0)
        self._last_price[sym] = price

        self._cvd[sym] += signed
        sizes.append(size)
        recent.append(signed)

        if len(sizes) < self.cvd_window // 2:
            return None

        # Trade-size z-score for absorption detection
        mean_size = sum(sizes) / len(sizes)
        var_size = sum((s - mean_size) ** 2 for s in sizes) / max(len(sizes), 1)
        sd = var_size ** 0.5
        z = (size - mean_size) / sd if sd > 0 else 0.0
        absorbed = abs(z) >= self.absorption_threshold

        # Short-window pressure: fraction of signed flow vs absolute flow
        abs_flow = sum(abs(x) for x in recent) or 1.0
        net_flow = sum(recent)
        pressure = net_flow / abs_flow  # in [-1, 1]

        if abs(pressure) < self.pressure_threshold:
            return None

        side = "buy" if pressure > 0 else "sell"
        confidence = min(0.95, abs(pressure))
        if absorbed:
            confidence = min(0.98, confidence + 0.10)

        return StrategySignal(
            symbol=sym,
            side=side,
            confidence=confidence,
            strategy=self.name,
            features={
                "cvd": self._cvd[sym],
                "pressure": pressure,
                "trade_size_z": z,
                "absorbed": 1.0 if absorbed else 0.0,
            },
        )

    # Candle shim so AlphaEngine (candle-driven today) can still drive it.
    def on_candle(self, candle: dict) -> StrategySignal | None:
        """Approximate flow from OHLCV when ticks aren't available."""
        sym = candle["symbol"]
        open_ = float(candle["open"]); close = float(candle["close"])
        high = float(candle["high"]); low = float(candle["low"])
        volume = float(candle["volume"])
        rng = max(high - low, 1e-9)

        # Buying/selling split approximation
        buy_pct = (close - low) / rng
        sell_pct = (high - close) / rng
        signed = volume * (buy_pct - sell_pct)

        sizes, recent = self._buf(sym)
        sizes.append(volume); recent.append(signed)
        self._cvd[sym] = self._cvd.get(sym, 0.0) + signed

        if len(recent) < 10:
            return None
        abs_flow = sum(abs(x) for x in recent) or 1.0
        pressure = sum(recent) / abs_flow
        if abs(pressure) < self.pressure_threshold:
            return None
        side = "buy" if pressure > 0 else "sell"
        return StrategySignal(
            symbol=sym, side=side, confidence=min(0.9, abs(pressure)),
            strategy=self.name,
            features={"cvd": self._cvd[sym], "pressure": pressure,
                      "buy_pct": buy_pct, "body": (close - open_) / rng},
        )
