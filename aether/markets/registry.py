"""
MarketRegistry — loads enabled markets from config and resolves their drivers.

This is the single place where market configuration turns into runnable
components. The rest of the system asks the registry "give me the live set
of markets and their drivers" and never knows venue-specific details.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .market import Market, MarketKind


@dataclass(slots=True)
class ResolvedMarket:
    """A market plus its concrete, instantiated driver."""

    market: Market
    driver: Any                        # MarketDataDriver & ExecutionDriver


class MarketRegistry:
    """Turn YAML market entries into live Market + Driver pairs."""

    def __init__(self) -> None:
        self._drivers_factories: dict[str, Any] = {}

    # ------------------------------------------------------------------ #
    def register_driver(self, name: str, factory) -> None:
        """Register a driver factory: factory(market, credentials) -> driver."""
        self._drivers_factories[name] = factory

    # ------------------------------------------------------------------ #
    def build(self, entries: list[dict], credentials_provider) -> list[ResolvedMarket]:
        resolved: list[ResolvedMarket] = []
        total_capital_pct = 0.0
        for entry in entries:
            if not entry.get("enabled", True):
                continue
            market = Market(
                name=entry["name"],
                kind=MarketKind(entry["kind"]),
                driver=entry["driver"],
                symbols=tuple(entry["symbols"]),
                capital_pct=float(entry["capital_pct"]),
                enabled=True,
                paper=bool(entry.get("paper", True)),
                tags=tuple(entry.get("tags", [])),
            )
            factory = self._drivers_factories.get(market.driver)
            if factory is None:
                raise KeyError(
                    f"unknown driver '{market.driver}' for market '{market.name}' — "
                    f"register it before calling build()"
                )
            driver = factory(market, credentials_provider)
            resolved.append(ResolvedMarket(market=market, driver=driver))
            total_capital_pct += market.capital_pct

        if total_capital_pct > 1.0001:
            raise ValueError(
                f"total capital allocation across markets is {total_capital_pct:.2%} "
                f"(must be <= 100%)"
            )
        return resolved
