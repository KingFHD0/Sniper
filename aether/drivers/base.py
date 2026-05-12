"""
Driver interfaces.

Every integration (CCXT, IBKR, Binance, MT5, Alpaca, etc.) implements these
two Protocols. The rest of the system does not know — nor care — which broker
is live.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from aether.data.tick_buffer import Tick
    from aether.execution.orders import Order, OrderResult


@runtime_checkable
class MarketDataDriver(Protocol):
    """Streams normalized ticks."""

    name: str

    def stream_ticks(self) -> AsyncIterator[Tick]: ...


@runtime_checkable
class ExecutionDriver(Protocol):
    """Routes orders to the venue and returns fills/rejects."""

    name: str

    async def place(self, order: Order) -> OrderResult: ...
    async def cancel(self, order_id: str) -> None: ...
