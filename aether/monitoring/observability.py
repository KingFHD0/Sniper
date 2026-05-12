"""
ObservabilityAgent — connects the EventBus to metrics + alerts.

Subscribes to every relevant topic, updates the Prometheus registry on the
fly, and routes critical events (risk vetoes, kill-switch, latency breaches,
recovery restarts) to the AlertRouter.
"""

from __future__ import annotations

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType

from .alerts import AlertRouter, Severity
from .prometheus import MetricRegistry


class ObservabilityAgent(Agent):
    name = "observability"

    def __init__(self, bus: EventBus, registry: MetricRegistry,
                 router: AlertRouter) -> None:
        super().__init__(bus)
        self.registry = registry
        self.router = router

    async def run(self) -> None:
        import asyncio

        fill_sub = await self.bus.subscribe(EventType.FILL)
        reject_sub = await self.bus.subscribe(EventType.REJECT)
        signal_sub = await self.bus.subscribe(EventType.SCORED_SIGNAL)
        veto_sub = await self.bus.subscribe(EventType.RISK_VETO)
        regime_sub = await self.bus.subscribe(EventType.REGIME)

        async def drain_fills() -> None:
            while True:
                ev = await fill_sub.queue.get()
                p = ev.payload
                self.registry.inc("trading_fills_total", {
                    "market": p.get("market", "?"),
                    "side": p.get("side", "?"),
                })
                self.registry.inc("trading_orders_total", {
                    "market": p.get("market", "?"), "result": "filled",
                })

        async def drain_rejects() -> None:
            while True:
                ev = await reject_sub.queue.get()
                p = ev.payload
                self.registry.inc("trading_orders_total", {
                    "market": p.get("market", "?"), "result": "rejected",
                })
                await self.router.send(
                    Severity.WARN, key=f"reject:{p.get('market','?')}",
                    title="Order rejected",
                    body=f"{p.get('symbol','?')} · {p.get('reason','?')}",
                )

        async def drain_signals() -> None:
            while True:
                ev = await signal_sub.queue.get()
                p = ev.payload
                self.registry.inc("trading_signals_total", {
                    "strategy": p.get("strategy", "?"),
                    "side": p.get("side", "?"),
                })
                self.registry.set("trading_ai_score", float(p.get("ai_score", 0.0)))

        async def drain_vetoes() -> None:
            while True:
                ev = await veto_sub.queue.get()
                reason = ev.payload.get("reason", "?")
                self.registry.inc("trading_risk_vetoes_total", {"reason": reason})
                sev = Severity.CRITICAL if "kill_switch" in reason else Severity.WARN
                await self.router.send(
                    sev, key=f"veto:{reason}",
                    title=f"Risk veto · {reason}",
                    body=str(ev.payload.get("signal", {}).get("symbol", "")),
                )

        async def drain_regimes() -> None:
            while True:
                ev = await regime_sub.queue.get()
                regime = ev.payload.get("regime", "ranging")
                await self.router.send(
                    Severity.INFO, key=f"regime:{regime}",
                    title="Market regime shift",
                    body=f"{ev.payload.get('symbol','?')} → {regime}",
                )

        await asyncio.gather(
            drain_fills(), drain_rejects(), drain_signals(),
            drain_vetoes(), drain_regimes(),
        )


__all__ = ["ObservabilityAgent"]
