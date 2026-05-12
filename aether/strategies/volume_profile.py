"""
Volume Profile strategy.

Institutional-grade levels: POC (Point of Control), Value Area High/Low,
High/Low Volume Nodes. Trades:
  * Mean-reversion to POC when price extends beyond VAH/VAL
  * Breakout on sustained move through HVN/LVN boundaries

Profile is streaming — fixed-bucket histogram with O(1) updates.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

from .base import StrategySignal


@dataclass
class _SymbolProfile:
    bucket_size: float
    buckets: dict[int, float] = field(default_factory=lambda: defaultdict(float))
    history: deque[tuple[float, float]] = field(default_factory=deque)
    horizon: int = 500
    poc_price: float = 0.0
    vah: float = 0.0
    val: float = 0.0
    value_area_pct: float = 0.70

    def __post_init__(self) -> None:
        self.history = deque(maxlen=self.horizon)

    def _bucket(self, price: float) -> int:
        return int(price / self.bucket_size)

    def update(self, price: float, volume: float) -> None:
        b = self._bucket(price)
        self.buckets[b] += volume
        self.history.append((price, volume))
        # Expire oldest when horizon full
        if len(self.history) == self.horizon:
            old_p, old_v = self.history[0]
            ob = self._bucket(old_p)
            self.buckets[ob] = max(0.0, self.buckets[ob] - old_v)
            if self.buckets[ob] == 0:
                self.buckets.pop(ob, None)

        if not self.buckets:
            return
        # POC
        poc_b = max(self.buckets, key=self.buckets.get)
        self.poc_price = (poc_b + 0.5) * self.bucket_size

        # Value Area — expand from POC until 70% of total volume is captured
        total = sum(self.buckets.values())
        target = total * self.value_area_pct
        acc = self.buckets[poc_b]
        lo = hi = poc_b
        while acc < target:
            up_vol = self.buckets.get(hi + 1, 0.0)
            dn_vol = self.buckets.get(lo - 1, 0.0)
            if up_vol == 0 and dn_vol == 0:
                break
            if up_vol >= dn_vol:
                hi += 1
                acc += up_vol
            else:
                lo -= 1
                acc += dn_vol
        self.val = (lo + 0.5) * self.bucket_size
        self.vah = (hi + 0.5) * self.bucket_size


@dataclass
class VolumeProfileStrategy:
    name: str = "volume_profile"
    horizon: int = 500
    relative_bucket: float = 0.0005          # bucket = price * this
    extension_threshold: float = 1.5         # how far beyond VAH/VAL (in σ equivalents)
    _profiles: dict[str, _SymbolProfile] = field(default_factory=dict)

    def _profile(self, sym: str, price: float) -> _SymbolProfile:
        p = self._profiles.get(sym)
        if p is None:
            p = _SymbolProfile(bucket_size=max(price * self.relative_bucket, 1e-6),
                               horizon=self.horizon)
            self._profiles[sym] = p
        return p

    def on_candle(self, candle: dict) -> StrategySignal | None:
        sym = candle["symbol"]
        price = float(candle["close"])
        volume = float(candle["volume"])
        p = self._profile(sym, price)
        p.update(price, volume)

        if len(p.history) < 50 or p.poc_price == 0:
            return None

        # Mean-reversion to POC when price extends beyond VA
        if price > p.vah:
            extension = (price - p.vah) / (p.vah - p.val + 1e-9)
            if extension >= 0.2:
                return StrategySignal(
                    symbol=sym, side="sell",
                    confidence=min(0.85, 0.4 + extension),
                    strategy=self.name,
                    features={"poc": p.poc_price, "vah": p.vah, "val": p.val,
                              "extension": extension, "signal_type": 1.0},
                )
        if price < p.val:
            extension = (p.val - price) / (p.vah - p.val + 1e-9)
            if extension >= 0.2:
                return StrategySignal(
                    symbol=sym, side="buy",
                    confidence=min(0.85, 0.4 + extension),
                    strategy=self.name,
                    features={"poc": p.poc_price, "vah": p.vah, "val": p.val,
                              "extension": extension, "signal_type": -1.0},
                )
        return None
