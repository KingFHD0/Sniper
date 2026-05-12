"""
MetaTrader 5 driver — Forex, Gold (XAU), Indices, Futures CFDs.

Paper mode: deterministic simulated market.
Live mode : `MetaTrader5` package (Windows-only; use Linux via wine or a
            dedicated MT5 bridge on a Windows VPS).

Install for live: pip install MetaTrader5
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass

from aether.data.tick_buffer import Tick
from aether.execution.orders import Order, OrderResult
from aether.logs.logger import get_logger
from aether.markets.market import Market

from .paper_core import PaperMarketEngine


@dataclass
class MT5Driver:
    market: Market
    credentials: dict
    name: str = "mt5"
    poll_interval: float = 0.25

    def __post_init__(self) -> None:
        self._log = get_logger("driver.mt5")
        self._paper = PaperMarketEngine(symbols=self.market.symbols, seed=33,
                                        volatility=0.0004)
        self._mt5 = None
        if not self.market.paper:
            self._init_live()

    # ------------------------------------------------------------------ #
    def _init_live(self) -> None:
        try:
            import MetaTrader5 as mt5  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "live MT5 trading requires `pip install MetaTrader5` on Windows"
            ) from exc
        login = int(self.credentials.get("MT5_LOGIN", 0))
        password = self.credentials.get("MT5_PASSWORD", "")
        server = self.credentials.get("MT5_SERVER", "")
        path = self.credentials.get("MT5_PATH", "")
        if not mt5.initialize(path=path or None, login=login or None,
                              password=password or None, server=server or None):
            raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
        for sym in self.market.symbols:
            mt5.symbol_select(sym, True)
        self._mt5 = mt5
        self._log.info("mt5.live.init", server=server)

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        if self.market.paper:
            async for t in self._paper.stream_ticks():
                yield t
            return
        mt5 = self._mt5
        assert mt5 is not None
        import time as _t
        while True:
            for sym in self.market.symbols:
                info = mt5.symbol_info_tick(sym)
                if info is None:
                    continue
                bid = float(info.bid); ask = float(info.ask)
                if bid <= 0 or ask <= 0:
                    continue
                yield Tick(
                    symbol=sym, price=(bid + ask) / 2,
                    size=float(getattr(info, "volume", 0.0)),
                    bid=bid, ask=ask,
                    timestamp=float(getattr(info, "time", _t.time())),
                )
            await asyncio.sleep(self.poll_interval)

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        if self.market.paper:
            return await self._paper.place(order)
        mt5 = self._mt5
        assert mt5 is not None
        tick = mt5.symbol_info_tick(order.symbol)
        if tick is None:
            return OrderResult(id=order.client_id, accepted=False,
                               reason=f"no_tick_for_{order.symbol}")
        action = mt5.TRADE_ACTION_DEAL
        order_type = (mt5.ORDER_TYPE_BUY if order.side == "buy"
                      else mt5.ORDER_TYPE_SELL)
        price = tick.ask if order.side == "buy" else tick.bid
        request = {
            "action": action, "symbol": order.symbol, "volume": float(order.quantity),
            "type": order_type, "price": price, "deviation": 20,
            "type_filling": mt5.ORDER_FILLING_IOC, "type_time": mt5.ORDER_TIME_GTC,
        }
        if order.stop is not None:
            request["sl"] = float(order.stop)
        if order.take_profit is not None:
            request["tp"] = float(order.take_profit)
        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            reason = getattr(result, "comment", None) or str(mt5.last_error())
            return OrderResult(id=order.client_id, accepted=False, reason=reason)
        return OrderResult(
            id=str(result.order),
            accepted=True,
            fill_price=float(result.price),
            filled_qty=float(result.volume),
        )

    async def cancel(self, order_id: str) -> None:
        if self.market.paper:
            return await self._paper.cancel(order_id)
        # MT5 uses position close rather than order cancel for market fills.
        self._log.info("mt5.cancel.noop", id=order_id)


def factory(market: Market, credentials_provider) -> MT5Driver:
    return MT5Driver(market=market, credentials=credentials_provider() or {})
