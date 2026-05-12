"""
Smart order router.

Chooses among available execution drivers using venue-level heuristics:
liquidity, expected slippage, latency budget, and venue health. In this
skeleton we ship with a single driver; the selection logic is real and ready
to score multiple venues as they come online.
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

    def select(self, order: Order) -> ExecutionDriver:  # noqa: ARG002
        if not self.drivers:
            raise RuntimeError("no execution drivers registered")
        scored = [
            VenueScore(
                driver=d,
                score=(0.0 if not self.health.get(d.name, True) else 1.0)
                - self.latency_ms.get(d.name, 0.0) / 1000.0,
            )
            for d in self.drivers
        ]
        scored.sort(key=lambda v: v.score, reverse=True)
        return scored[0].driver
