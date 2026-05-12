"""
Alpaca driver — US equities + ETFs + crypto.

Paper mode: deterministic simulated market OR real Alpaca paper account
            (the SDK supports a hosted paper-trading endpoint).
Live mode : Alpaca live endpoint.

Install for live: pip install alpaca-py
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
class AlpacaDriver:
    market: Market
    credentials: dict
    name: str = "alpaca"

    def __post_init__(self) -> None:
        self._log = get_logger("driver.alpaca")
        self._paper_sim = PaperMarketEngine(symbols=self.market.symbols, seed=44,
                                            volatility=0.0006)
        self._trading = None
        self._data_stream = None
        # Only initialize the hosted client when we're using real Alpaca
        # (paper OR live on their servers). `paper=True` in our config with
        # ALPACA_HOSTED=false keeps us in the local simulator.
        if self.credentials.get("ALPACA_HOSTED", "false").lower() == "true":
            self._init_hosted()

    # ------------------------------------------------------------------ #
    def _init_hosted(self) -> None:
        try:
            from alpaca.trading.client import TradingClient  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "hosted Alpaca requires `pip install alpaca-py`"
            ) from exc
        self._trading = TradingClient(
            api_key=self.credentials.get("ALPACA_API_KEY", ""),
            secret_key=self.credentials.get("ALPACA_API_SECRET", ""),
            paper=bool(self.market.paper),
        )
        self._log.info("alpaca.hosted.init", paper=self.market.paper)

    # ------------------------------------------------------------------ #
    async def stream_ticks(self) -> AsyncIterator[Tick]:
        if self._trading is None:
            async for t in self._paper_sim.stream_ticks():
                yield t
            return
        # Live / hosted paper: bridge Alpaca's async stock stream → our Tick type.
        import asyncio
        from alpaca.data.live import StockDataStream  # type: ignore

        stream = StockDataStream(
            api_key=self.credentials["ALPACA_API_KEY"],
            secret_key=self.credentials["ALPACA_API_SECRET"],
        )
        queue: asyncio.Queue[Tick] = asyncio.Queue(maxsize=10_000)

        async def on_quote(quote) -> None:
            if not (quote.bid_price and quote.ask_price):
                return
            await queue.put(Tick(
                symbol=quote.symbol,
                price=(quote.bid_price + quote.ask_price) / 2,
                size=float(quote.bid_size + quote.ask_size),
                bid=float(quote.bid_price), ask=float(quote.ask_price),
                timestamp=quote.timestamp.timestamp(),
            ))

        stream.subscribe_quotes(on_quote, *self.market.symbols)
        asyncio.create_task(stream._run_forever())          # internal runner
        while True:
            yield await queue.get()

    # ------------------------------------------------------------------ #
    async def place(self, order: Order) -> OrderResult:
        if self._trading is None:
            return await self._paper_sim.place(order)
        from alpaca.trading.requests import LimitOrderRequest, MarketOrderRequest
        from alpaca.trading.enums import OrderSide, TimeInForce
        side = OrderSide.BUY if order.side == "buy" else OrderSide.SELL
        if order.type == "market":
            req = MarketOrderRequest(symbol=order.symbol, qty=order.quantity,
                                     side=side, time_in_force=TimeInForce.DAY)
        else:
            req = LimitOrderRequest(symbol=order.symbol, qty=order.quantity,
                                    side=side, limit_price=order.price,
                                    time_in_force=TimeInForce.DAY)
        try:
            resp = self._trading.submit_order(req)
        except Exception as exc:  # noqa: BLE001
            return OrderResult(id=order.client_id, accepted=False, reason=str(exc))
        return OrderResult(
            id=str(resp.id),
            accepted=True,
            fill_price=float(resp.filled_avg_price or order.price or 0.0),
            filled_qty=float(resp.filled_qty or order.quantity),
        )

    async def cancel(self, order_id: str) -> None:
        if self._trading is None:
            return await self._paper_sim.cancel(order_id)
        try:
            self._trading.cancel_order_by_id(order_id)
        except Exception as exc:  # noqa: BLE001
            self._log.warning("alpaca.cancel.failed", id=order_id, error=str(exc))


def factory(market: Market, credentials_provider) -> AlpacaDriver:
    return AlpacaDriver(market=market, credentials=credentials_provider() or {})
