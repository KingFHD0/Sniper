"""
Smart order router.

In a single-venue setup it scores venues by health and latency.
In multi-market mode every driver owns its symbol universe, so the router
maps (symbol → driver) using each driver's `market.symbols`. If only one
driver matches the symbol, it wins; otherwise the router falls back to
latency/health scoring.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from aether.drivers.base import ExecutionDriver

from .orders import Order


@dataclass(slots=True)
class VenueScore:
    driver: ExecutionDriver
    score: float


@dataclass(slots=True)
class SmartRouter:
    drivers: list[ExecutionDriver]
    latency_ms: dict[str, float] = field(default_factory=dict)
    health: dict[str, bool] = field(default_factory=dict)

    def select(self, order: Order) -> ExecutionDriver:
        if not self.drivers:
            raise RuntimeError("no execution drivers registered")

        # 1) Prefer a driver whose market explicitly lists this symbol.
        candidates = [
            d for d in self.drivers
            if getattr(getattr(d, "market", None), "symbols", ())
            and order.symbol in d.market.symbols
        ]
        if len(candidates) == 1:
            return candidates[0]
        pool = candidates or self.drivers

        # 2) Score by health + latency (lower latency wins).
        scored = [
            VenueScore(
                driver=d,
                score=(0.0 if not self.health.get(d.name, True) else 1.0)
                - self.latency_ms.get(d.name, 0.0) / 1000.0,
            )
            for d in pool
        ]
        scored.sort(key=lambda v: v.score, reverse=True)
        return scored[0].driver
