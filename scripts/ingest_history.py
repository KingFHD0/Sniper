"""
Ingest historical OHLCV bars into the HistoryStore.

Usage:
    python -m scripts.ingest_history binance 1h 30
        # fetch 30 days of 1h bars for every binance_spot symbol in config
    python -m scripts.ingest_history binance 5m 7 BTCUSDT ETHUSDT
        # restrict to specific symbols

The store writes to state/history/<venue>/<symbol>/<interval>.parquet
(Parquet when pyarrow is installed; CSV.gz otherwise).
"""

from __future__ import annotations

import asyncio
import os
import sys
import time

from aether.data.history_store import HistoryStore
from aether.data.ingest import AlpacaBarIngestor, BinanceKlineIngestor
from aether.logs.logger import configure_logging, get_logger
from config.settings import get_settings


async def run(venue: str, interval: str, days: int,
              symbol_filter: list[str]) -> None:
    configure_logging()
    log = get_logger("ingest")
    settings = get_settings()
    store = HistoryStore()

    # Collect symbols across all enabled markets that match `venue`
    symbols: list[str] = []
    for m in settings.markets:
        if not m.enabled:
            continue
        if venue in (m.driver, m.name):
            symbols.extend(m.symbols)
    symbols = sorted(set(symbols))
    if symbol_filter:
        symbols = [s for s in symbols if s in symbol_filter]

    if not symbols:
        log.error("ingest.no_symbols", venue=venue)
        return

    log.info("ingest.start", venue=venue, interval=interval,
             days=days, symbols=symbols)
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - days * 86_400_000

    total = 0
    if venue == "binance":
        ingestor = BinanceKlineIngestor(store=store)
        for sym in symbols:
            written = await ingestor.fetch(sym, interval, start_ms, end_ms)
            log.info("ingest.symbol", symbol=sym, written=written)
            total += written
    elif venue == "alpaca":
        key = os.getenv("ALPACA_API_KEY") or ""
        secret = os.getenv("ALPACA_API_SECRET") or ""
        if not key or not secret:
            log.error("ingest.alpaca.missing_credentials")
            return
        from datetime import datetime, timedelta, timezone
        end_iso = datetime.now(timezone.utc).isoformat()
        start_iso = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        ingestor = AlpacaBarIngestor(store=store, api_key=key, api_secret=secret)
        for sym in symbols:
            written = await ingestor.fetch(sym, interval, start_iso, end_iso)
            log.info("ingest.symbol", symbol=sym, written=written)
            total += written
    else:
        log.error("ingest.unknown_venue", venue=venue)
        return

    log.info("ingest.done", venue=venue, interval=interval, rows=total)
    for key, rows in store.stats().items():
        log.info("ingest.stored", dataset=key, rows=rows)


def main() -> None:
    argv = sys.argv[1:]
    if len(argv) < 3:
        print(__doc__)
        sys.exit(1)
    venue = argv[0]
    interval = argv[1]
    days = int(argv[2])
    symbol_filter = argv[3:]
    asyncio.run(run(venue, interval, days, symbol_filter))


if __name__ == "__main__":
    main()
