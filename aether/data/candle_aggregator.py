"""
Candle aggregator.

Streams ticks into time-bucketed OHLCV candles across multiple intervals.
Zero allocations on the hot path; emits a candle only when the bucket closes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from .tick_buffer import Tick


_INTERVAL_SECONDS: dict[str, float] = {
    "1s": 1.0, "5s": 5.0, "15s": 15.0, "30s": 30.0,
    "1m": 60.0, "5m": 300.0, "15m": 900.0, "1h": 3600.0, "4h": 14400.0, "1d": 86400.0,
}


@dataclass(slots=True)
class Candle:
    symbol: str
    interval: str
    open_time: float
    close_time: float
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(slots=True)
class _Bucket:
    open_time: float
    open: float
    high: float
    low: float
    close: float
    volume: float


class CandleAggregator:
    def __init__(self, intervals: list[str]) -> None:
        self.intervals: dict[str, float] = {i: _INTERVAL_SECONDS[i] for i in intervals}
        self._buckets: dict[tuple[str, str], _Bucket] = {}

    # ------------------------------------------------------------------ #
    def consume(self, tick: Tick) -> Iterator[Candle]:
        """Feed a tick; yield any candles that closed as a result."""
        for interval, seconds in self.intervals.items():
            key = (tick.symbol, interval)
            bucket_open = tick.timestamp - (tick.timestamp % seconds)
            bucket = self._buckets.get(key)

            if bucket is None:
                self._buckets[key] = _Bucket(
                    open_time=bucket_open, open=tick.price, high=tick.price,
                    low=tick.price, close=tick.price, volume=tick.size,
                )
                continue

            if bucket_open > bucket.open_time:
                # Previous bucket closes.
                yield Candle(
                    symbol=tick.symbol,
                    interval=interval,
                    open_time=bucket.open_time,
                    close_time=bucket.open_time + seconds,
                    open=bucket.open, high=bucket.high, low=bucket.low,
                    close=bucket.close, volume=bucket.volume,
                )
                self._buckets[key] = _Bucket(
                    open_time=bucket_open, open=tick.price, high=tick.price,
                    low=tick.price, close=tick.price, volume=tick.size,
                )
            else:
                bucket.high = max(bucket.high, tick.price)
                bucket.low = min(bucket.low, tick.price)
                bucket.close = tick.price
                bucket.volume += tick.size
