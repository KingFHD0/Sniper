"""
Binance driver — Crypto spot and USDT-M futures.

Paper mode: deterministic simulated market.
Live mode : python-binance async client + WebSocket ticker stream.

The external SDK is imported lazily so the system runs without it installed
in paper mode — install with: pip install python-binance
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from aether.data.tick_buffer import Tick
from aether.execution.orders import Order, OrderResult
from aether.markets.market import Market
from aether.logs.logger import get_logger

from .paper_core import PaperMarketEngine


@dataclass
class BinanceDriver:
    """Concrete driver for the Binance venue."""

    market: Market
    credentials: dict
    name: str = "binance"

    def __post_init__(self) -> None:
        self._log = get_logger("driver.binance")
        self._paper = PaperMarketEngine(symbols=self.market.symbols, seed=11)
        self._live = None if self.market.paper else self._build_live_client()

    # ------------------------------------------------------------------ #
    def _build_live_client(self):
        """Lazy import so paper-mode users don't need the SDK installed."""
        try:
            from binance import AsyncClient  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "live Binance trading requires `pip install python-binance`"
            ) from exc
        api_key = self.credentials.get("BINANCE_API_KEY")
        api_secret = self.credentials.get("BINANCE_API_SECRET")
        if not api_key or not api_secret:
            raise RuntimeError("BINANCE_API_KEY / BINANCE_API_SECRET missing in vault")
        self._log.info("binance.live.init", testnet=self.credentials.get("BINANCE_TESTNET", True))
        return AsyncClient(api_key=api_key, api_secret=api_secret)

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        if self.market.paper:
            async for t in self._paper.stream_ticks():
                yield t
            return
        # Live: subscribe to bookTicker for every configured symbol.
        from binance import BinanceSocketManager  # type: ignore
        bm = BinanceSocketManager(self._live)
        async with bm.multiplex_socket(
            [f"{s.lower()}@bookTicker" for s in self.market.symbols]
        ) as stream:
            while True:
                msg = await stream.recv()
                data = msg.get("data", {})
                if "s" not in data:
                    continue
                bid = float(data["b"]); ask = float(data["a"])
                yield Tick(
                    symbol=data["s"], price=(bid + ask) / 2,
                    size=float(data.get("B", 0.0)) + float(data.get("A", 0.0)),
                    bid=bid, ask=ask,
                    timestamp=float(data.get("T", 0.0)) / 1000.0 or 0.0,
                )

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        if self.market.paper:
            return await self._paper.place(order)
        # Live: translate our neutral Order into a Binance order.
        params = {
            "symbol": order.symbol,
            "side": order.side.upper(),
            "type": "MARKET" if order.type == "market" else "LIMIT",
            "quantity": order.quantity,
        }
        if order.type == "limit":
            params["price"] = order.price
            params["timeInForce"] = "GTC"
        try:
            resp = await self._live.create_order(**params)
        except Exception as exc:  # noqa: BLE001
            return OrderResult(id=order.client_id, accepted=False, reason=str(exc))
        return OrderResult(
            id=str(resp.get("orderId", order.client_id)),
            accepted=True,
            fill_price=float(resp.get("avgPrice") or resp.get("price") or 0.0),
            filled_qty=float(resp.get("executedQty") or order.quantity),
        )

    async def cancel(self, order_id: str) -> None:
        if self.market.paper:
            return await self._paper.cancel(order_id)
        try:
            await self._live.cancel_order(orderId=order_id)
        except Exception as exc:  # noqa: BLE001
            self._log.warning("binance.cancel.failed", id=order_id, error=str(exc))


def factory(market: Market, credentials_provider) -> BinanceDriver:
    return BinanceDriver(market=market, credentials=credentials_provider() or {})
