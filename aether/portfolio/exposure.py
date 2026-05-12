"""Live exposure tracker. O(1) update on every fill."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(slots=True)
class ExposureTracker:
    positions: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    notional: dict[str, float] = field(default_factory=lambda: defaultdict(float))

    def apply_fill(self, symbol: str, side: str, qty: float, price: float) -> None:
        signed = qty if side == "buy" else -qty
        self.positions[symbol] += signed
        self.notional[symbol] = self.positions[symbol] * price

    def gross_exposure(self) -> float:
        return sum(abs(n) for n in self.notional.values())

    def net_exposure(self) -> float:
        return sum(self.notional.values())
