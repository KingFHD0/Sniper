"""HistoryStore — write, read, dedupe, stats."""

from __future__ import annotations

import tempfile
import time

from aether.data.history_store import Bar, HistoryStore


def test_write_read_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        s = HistoryStore(root=tmp)
        t0 = int(time.time())
        bars = [Bar(ts=t0 + i*60, open=1.0+i*0.1, high=1.2+i*0.1,
                    low=0.9+i*0.1, close=1.1+i*0.1, volume=1.0) for i in range(50)]
        n = s.write("binance", "BTCUSDT", "1m", bars)
        assert n == 50
        read = list(s.read("binance", "BTCUSDT", "1m"))
        assert len(read) == 50
        assert read[0].close == bars[0].close


def test_dedupes_on_overlap() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        s = HistoryStore(root=tmp)
        t0 = int(time.time())
        old = [Bar(ts=t0 + i*60, open=1, high=1, low=1, close=1, volume=1)
               for i in range(100)]
        s.write("binance", "X", "1m", old)
        # Overlapping newer data — newer wins on conflict
        new = [Bar(ts=t0 + i*60, open=9, high=9, low=9, close=9, volume=9)
               for i in range(95, 110)]
        s.write("binance", "X", "1m", new)
        read = list(s.read("binance", "X", "1m"))
        assert len(read) == 110
        assert read[100].close == 9


def test_stats_reports_counts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        s = HistoryStore(root=tmp)
        t0 = int(time.time())
        s.write("binance", "X", "1m",
                 [Bar(ts=t0+i, open=1, high=1, low=1, close=1, volume=1)
                  for i in range(10)])
        stats = s.stats()
        assert stats.get("binance/X/1m") == 10
