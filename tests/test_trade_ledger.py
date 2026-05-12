"""TradeLedger — FIFO lot matching + persistence."""

from __future__ import annotations

import tempfile
from pathlib import Path

from aether.portfolio.ledger import TradeLedger


def test_long_round_trip_produces_pnl() -> None:
    L = TradeLedger(storage_path=None)
    # Long entry
    L.record_fill("binance", "BTCUSDT", "buy",  1.0, 100.0, strategy="ens", ts=1.0)
    # Close with profit
    closed = L.record_fill("binance", "BTCUSDT", "sell", 1.0, 110.0, strategy="ens", ts=5.0)
    assert len(closed) == 1
    r = closed[0]
    assert r.side == "long"
    assert abs(r.pnl - 10.0) < 1e-9
    assert abs(r.pnl_pct - 0.10) < 1e-9
    assert r.strategy == "ens"
    assert r.hold_seconds == 4.0


def test_short_round_trip_produces_pnl() -> None:
    L = TradeLedger(storage_path=None)
    L.record_fill("bybit", "ETHUSDT", "sell", 2.0, 100.0)
    closed = L.record_fill("bybit", "ETHUSDT", "buy", 2.0, 95.0)
    assert len(closed) == 1 and closed[0].side == "short"
    assert abs(closed[0].pnl - 10.0) < 1e-9    # (100-95) * 2


def test_fifo_matching_across_multiple_lots() -> None:
    L = TradeLedger(storage_path=None)
    L.record_fill("m", "X", "buy", 1.0, 100.0)
    L.record_fill("m", "X", "buy", 1.0, 110.0)
    closed = L.record_fill("m", "X", "sell", 1.5, 120.0)
    # Should close 1.0 @ 100 and 0.5 @ 110 → P&L = 20 + 5 = 25
    assert len(closed) == 2
    total = sum(r.pnl for r in closed)
    assert abs(total - 25.0) < 1e-9


def test_attribution_by_strategy() -> None:
    L = TradeLedger(storage_path=None)
    L.record_fill("m", "X", "buy",  1.0, 100.0, strategy="A")
    L.record_fill("m", "X", "sell", 1.0, 105.0, strategy="A")
    L.record_fill("m", "Y", "buy",  1.0, 100.0, strategy="B")
    L.record_fill("m", "Y", "sell", 1.0,  90.0, strategy="B")
    byA = L.by_strategy()
    assert byA["A"]["pnl"] == 5.0 and byA["A"]["win_rate"] == 1.0
    assert byA["B"]["pnl"] == -10.0 and byA["B"]["win_rate"] == 0.0


def test_persistence_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "trades.csv"
        L = TradeLedger(storage_path=path)
        L.record_fill("m", "X", "buy",  1.0, 100.0, strategy="A")
        L.record_fill("m", "X", "sell", 1.0, 105.0, strategy="A")
        assert path.exists()
        # Reload
        L2 = TradeLedger(storage_path=path)
        assert len(L2.trades) == 1 and abs(L2.trades[0].pnl - 5.0) < 1e-9
