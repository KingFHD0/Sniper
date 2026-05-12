"""
Tick buffer — a bounded, lock-free ring for incoming ticks.

Downstream consumers (candle aggregator, microstructure analyzers, replay
engine) read from the buffer without blocking the WebSocket feed.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable


@dataclass(slots=True, frozen=True)
class Tick:
    symbol: str
    price: float
    size: float
    bid: float
    ask: float
    timestamp: float

    @property
    def spread(self) -> float:
        return max(self.ask - self.bid, 0.0)

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2.0 if self.ask and self.bid else self.price


class TickBuffer:
    """Bounded FIFO ring. O(1) append, O(n) drain."""

    def __init__(self, capacity: int) -> None:
        self._buf: deque[Tick] = deque(maxlen=capacity)

    def append(self, tick: Tick) -> None:
        self._buf.append(tick)

    def extend(self, ticks: Iterable[Tick]) -> None:
        self._buf.extend(ticks)

    def drain(self) -> list[Tick]:
        out = list(self._buf)
        self._buf.clear()
        return out

    def __len__(self) -> int:
        return len(self._buf)

    def latest(self) -> Tick | None:
        return self._buf[-1] if self._buf else None
