"""Order and result types. Immutable, serializable, broker-agnostic."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

Side = Literal["buy", "sell"]
OrderType = Literal["market", "limit", "stop", "twap", "vwap"]


@dataclass(slots=True, frozen=True)
class Order:
    symbol: str
    side: Side
    quantity: float
    type: OrderType = "market"
    price: float | None = None
    stop: float | None = None
    take_profit: float | None = None
    client_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    strategy: str = "default"


@dataclass(slots=True, frozen=True)
class OrderResult:
    id: str
    accepted: bool
    fill_price: float | None = None
    filled_qty: float = 0.0
    reason: str | None = None
    latency_ms: float = 0.0
