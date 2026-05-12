"""
The `Market` — a normalized description of any tradable venue.

One Market = one (driver, account, symbol-universe). The system treats all
markets uniformly; the only place venue-specific behavior exists is inside
the Driver implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class MarketKind(str, Enum):
    CRYPTO_SPOT = "crypto_spot"
    CRYPTO_FUTURES = "crypto_futures"
    FOREX = "forex"
    METALS = "metals"
    INDICES = "indices"
    STOCKS = "stocks"


@dataclass(slots=True, frozen=True)
class Market:
    """A venue we trade on. Uniform across Binance, Bybit, MT5, Alpaca, etc."""

    name: str                          # "binance_spot", "mt5_forex", ...
    kind: MarketKind
    driver: str                        # driver id registered in DriverRegistry
    symbols: tuple[str, ...]           # universe we care about on this venue
    capital_pct: float                 # share of global equity allocated (0..1)
    enabled: bool = True
    paper: bool = True                 # paper vs live — flip a single flag
    tags: tuple[str, ...] = field(default_factory=tuple)

    def describe(self) -> str:
        mode = "PAPER" if self.paper else "LIVE"
        return f"{self.name} · {self.kind.value} · {mode} · {len(self.symbols)} symbols"
