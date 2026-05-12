"""
RiskAgent — the veto authority.

Every `ScoredSignal` passes through here before it becomes an `OrderEvent`.
Risk converts a signal into a sized order using:
  * dynamic equity-percent sizing (never fixed lots)
  * ATR-based stop placement
  * Kelly cap
  * drawdown throttle
  * kill-switch
  * cross-market budget enforcement (when cross_market is provided)

Risk never asks permission. It has veto authority over the execution layer.
"""

from __future__ import annotations

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType, OrderEvent, SystemEvent
from aether.execution.orders import Order
from config.settings import RiskConfig

from .cross_market import CrossMarketRisk
from .drawdown_guard import DrawdownGuard
from .kelly_sizer import KellySizer
from .kill_switch import KillSwitch


class RiskAgent(Agent):
    name = "risk"

    def __init__(
        self,
        bus: EventBus,
        cfg: RiskConfig,
        equity_provider,                      # callable () -> float
        cross_market: CrossMarketRisk | None = None,
    ) -> None:
        super().__init__(bus)
        self.cfg = cfg
        self.equity_provider = equity_provider
        self.cross_market = cross_market
        self.sizer = KellySizer(
            risk_per_trade_pct=cfg.equity_risk_per_trade_pct,
            cap=cfg.kelly_fraction_cap,
        )
        self.guard = DrawdownGuard(
            max_drawdown_pct=cfg.max_drawdown_pct,
            max_daily_loss_pct=cfg.max_daily_loss_pct,
        )
        self.killswitch = KillSwitch(threshold_drawdown_pct=cfg.kill_switch_drawdown_pct)

    async def run(self) -> None:
        # Watch fills so CrossMarketRisk budgets stay accurate in real time.
        import asyncio

        async def drain_scored() -> None:
            async for ev in self.bus.stream(EventType.SCORED_SIGNAL):
                await self._evaluate(ev.payload)

        async def drain_fills() -> None:
            async for ev in self.bus.stream(EventType.FILL):
                if self.cross_market is not None:
                    market = ev.payload.get("market", "unknown")
                    notional = float(ev.payload.get("qty", 0.0)) * float(ev.payload.get("price", 0.0))
                    self.cross_market.on_fill(market, notional)

        await asyncio.gather(drain_scored(), drain_fills())

    async def _evaluate(self, signal: dict) -> None:
        equity = float(self.equity_provider())
        self.guard.update_equity(equity)

        if self.killswitch.check(self.guard.current_drawdown):
            await self._publish_veto(signal, "kill_switch_tripped")
            return

        if (reason := self.guard.veto()):
            await self._publish_veto(signal, reason)
            return

        price = float(signal.get("price", 0.0)) or 1.0
        atr = float(signal.get("atr", price * 0.002))
        stop_distance = atr * self.cfg.atr_stop_multiplier

        qty = self.sizer.quantity(
            equity=equity,
            price=price,
            stop_distance=stop_distance,
            win_prob=float(signal.get("confidence", 0.5)),
            win_loss_ratio=float(signal.get("win_loss_ratio", 1.5)),
        )
        if qty <= 0:
            await self._publish_veto(signal, "zero_size")
            return

        # Cross-market budget gate
        if self.cross_market is not None:
            notional = qty * price
            market = signal.get("market", "unknown")
            if (reason := self.cross_market.veto(market, notional, equity)):
                await self._publish_veto(signal, reason)
                return

        side = signal["side"]
        stop = price - stop_distance if side == "buy" else price + stop_distance
        order = Order(
            symbol=signal["symbol"],
            side=side,
            quantity=qty,
            type="market",
            price=price,
            stop=stop,
            strategy=signal.get("strategy", "default"),
        )
        order_payload = dict(order.__dict__)
        order_payload["market"] = signal.get("market", "unknown")
        await self.bus.publish(OrderEvent(source=self.name, payload=order_payload))

    async def _publish_veto(self, signal: dict, reason: str) -> None:
        await self.bus.publish(
            SystemEvent(
                type=EventType.RISK_VETO,
                source=self.name,
                payload={"signal": signal, "reason": reason},
            )
        )
