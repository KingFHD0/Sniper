"""
Bybit driver — Crypto spot and linear futures.

Paper mode: deterministic simulated market.
Live mode : `pybit` unified trading SDK + WebSocket public stream.

Install for live: pip install pybit
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from aether.data.tick_buffer import Tick
from aether.execution.orders import Order, OrderResult
from aether.logs.logger import get_logger
from aether.markets.market import Market

from .paper_core import PaperMarketEngine


@dataclass
class BybitDriver:
    market: Market
    credentials: dict
    name: str = "bybit"

    def __post_init__(self) -> None:
        self._log = get_logger("driver.bybit")
        self._paper = PaperMarketEngine(symbols=self.market.symbols, seed=22)
        self._live_http = None if self.market.paper else self._build_live_http()

    # ------------------------------------------------------------------ #
    def _build_live_http(self):
        try:
            from pybit.unified_trading import HTTP  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("live Bybit trading requires `pip install pybit`") from exc
        return HTTP(
            testnet=bool(self.credentials.get("BYBIT_TESTNET", True)),
            api_key=self.credentials.get("BYBIT_API_KEY"),
            api_secret=self.credentials.get("BYBIT_API_SECRET"),
        )

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        if self.market.paper:
            async for t in self._paper.stream_ticks():
                yield t
            return
        # Live: pybit has a threaded WebSocket client; we bridge it with asyncio.
        import asyncio
        from pybit.unified_trading import WebSocket  # type: ignore

        queue: asyncio.Queue[Tick] = asyncio.Queue(maxsize=10_000)
        loop = asyncio.get_running_loop()

        def on_message(msg: dict) -> None:
            data = msg.get("data") or {}
            sym = data.get("symbol") or msg.get("topic", "").split(".")[-1]
            bid = float(data.get("bid1Price") or 0.0)
            ask = float(data.get("ask1Price") or 0.0)
            if not sym or not ask or not bid:
                return
            tick = Tick(
                symbol=sym, price=(bid + ask) / 2,
                size=float(data.get("volume24h") or 0.0),
                bid=bid, ask=ask,
                timestamp=float(msg.get("ts", 0)) / 1000.0 or 0.0,
            )
            loop.call_soon_threadsafe(queue.put_nowait, tick)

        ws = WebSocket(
            testnet=bool(self.credentials.get("BYBIT_TESTNET", True)),
            channel_type="linear",
        )
        for sym in self.market.symbols:
            ws.ticker_stream(symbol=sym, callback=on_message)

        while True:
            yield await queue.get()

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        if self.market.paper:
            return await self._paper.place(order)
        try:
            resp = self._live_http.place_order(
                category="linear",
                symbol=order.symbol,
                side="Buy" if order.side == "buy" else "Sell",
                orderType="Market" if order.type == "market" else "Limit",
                qty=str(order.quantity),
                price=str(order.price) if order.type == "limit" else None,
                timeInForce="GTC",
            )
        except Exception as exc:  # noqa: BLE001
            return OrderResult(id=order.client_id, accepted=False, reason=str(exc))
        result = (resp or {}).get("result", {}) or {}
        return OrderResult(
            id=str(result.get("orderId", order.client_id)),
            accepted=True,
            fill_price=float(order.price or 0.0),
            filled_qty=float(order.quantity),
        )

    async def cancel(self, order_id: str) -> None:
        if self.market.paper:
            return await self._paper.cancel(order_id)
        try:
            self._live_http.cancel_order(category="linear", orderId=order_id)
        except Exception as exc:  # noqa: BLE001
            self._log.warning("bybit.cancel.failed", id=order_id, error=str(exc))


def factory(market: Market, credentials_provider) -> BybitDriver:
    return BybitDriver(market=market, credentials=credentials_provider() or {})
