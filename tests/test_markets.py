"""Markets + registry + paper drivers end-to-end."""

from __future__ import annotations

import asyncio

import pytest

from aether.markets.market import Market, MarketKind
from aether.markets.registry import MarketRegistry


def test_market_registry_enforces_capital_sum() -> None:
    from aether.drivers import binance as binance_drv

    reg = MarketRegistry()
    reg.register_driver("binance", binance_drv.factory)
    entries = [
        {"name": "a", "kind": "crypto_spot", "driver": "binance",
         "symbols": ["BTCUSDT"], "capital_pct": 0.7, "paper": True},
        {"name": "b", "kind": "crypto_spot", "driver": "binance",
         "symbols": ["ETHUSDT"], "capital_pct": 0.7, "paper": True},
    ]
    with pytest.raises(ValueError):
        reg.build(entries, lambda: {})


def test_registry_builds_multiple_markets() -> None:
    from aether.drivers import alpaca as alpaca_drv
    from aether.drivers import binance as binance_drv

    reg = MarketRegistry()
    reg.register_driver("binance", binance_drv.factory)
    reg.register_driver("alpaca", alpaca_drv.factory)
    entries = [
        {"name": "crypto", "kind": "crypto_spot", "driver": "binance",
         "symbols": ["BTCUSDT"], "capital_pct": 0.5, "paper": True},
        {"name": "stocks", "kind": "stocks", "driver": "alpaca",
         "symbols": ["SPY"], "capital_pct": 0.4, "paper": True},
    ]
    resolved = reg.build(entries, lambda: {})
    assert len(resolved) == 2
    assert {r.market.name for r in resolved} == {"crypto", "stocks"}


@pytest.mark.asyncio
async def test_paper_driver_produces_ticks_and_fills() -> None:
    from aether.drivers import binance as binance_drv
    from aether.execution.orders import Order

    m = Market(name="x", kind=MarketKind.CRYPTO_SPOT, driver="binance",
               symbols=("BTCUSDT", "ETHUSDT"), capital_pct=0.5, paper=True)
    d = binance_drv.factory(m, lambda: {})

    # Collect a few ticks
    ticks = []
    async def collect():
        async for t in d.stream_ticks():
            ticks.append(t)
            if len(ticks) >= 6:
                return
    await asyncio.wait_for(collect(), timeout=2.0)
    assert len(ticks) >= 6
    symbols = {t.symbol for t in ticks}
    assert symbols == {"BTCUSDT", "ETHUSDT"}

    # Paper fill
    order = Order(symbol="BTCUSDT", side="buy", quantity=0.01)
    result = await d.place(order)
    assert result.accepted
    assert result.filled_qty == 0.01
    assert result.fill_price > 0
