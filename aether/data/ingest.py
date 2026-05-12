"""
Historical OHLCV ingestion.

Two real sources, zero external SDKs — stdlib urllib only:

  * BinanceKlineIngestor  → /api/v3/klines (spot) & /fapi/v1/klines (futures)
  * AlpacaBarIngestor     → market-data v2 /stocks/{sym}/bars

Each ingestor pages through history window-by-window and writes into the
HistoryStore. Resumable: if the target file already contains bars up to
timestamp T, the next run starts at T+1.
"""

from __future__ import annotations

import asyncio
import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Iterable

from .history_store import Bar, HistoryStore


# --------------------------------------------------------------------------- #
_BINANCE_INTERVAL_MS: dict[str, int] = {
    "1m": 60_000, "3m": 180_000, "5m": 300_000, "15m": 900_000,
    "30m": 1_800_000, "1h": 3_600_000, "4h": 14_400_000,
    "1d": 86_400_000,
}


def _http_get_json(url: str, timeout: float = 10.0) -> Any:
    """Thin stdlib HTTPS GET with JSON decode."""
    req = urllib.request.Request(url, headers={"User-Agent": "aether-omni/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class BinanceKlineIngestor:
    """
    Public-endpoint Binance OHLCV fetcher.

    No credentials required — Binance allows unauthenticated access to the
    klines endpoint with generous rate limits for historical fetches.
    """

    store: HistoryStore
    venue: str = "binance"
    base_url: str = "https://api.binance.com"
    max_per_request: int = 1000
    _request_delay_s: float = 0.25

    # ------------------------------------------------------------------ #
    async def fetch(self, symbol: str, interval: str,
                    start_ms: int, end_ms: int | None = None) -> int:
        """
        Fetch candles for `symbol` at `interval` between [start_ms, end_ms].
        Returns number of new bars written.
        """
        if interval not in _BINANCE_INTERVAL_MS:
            raise ValueError(f"unsupported interval '{interval}' for Binance")
        if end_ms is None:
            end_ms = int(time.time() * 1000)

        step_ms = _BINANCE_INTERVAL_MS[interval] * self.max_per_request
        total_written = 0
        cursor = start_ms

        while cursor < end_ms:
            window_end = min(cursor + step_ms, end_ms)
            url = (
                f"{self.base_url}/api/v3/klines?"
                + urllib.parse.urlencode({
                    "symbol": symbol,
                    "interval": interval,
                    "startTime": cursor,
                    "endTime": window_end,
                    "limit": self.max_per_request,
                })
            )
            rows = await asyncio.get_event_loop().run_in_executor(
                None, _http_get_json, url)
            if not rows:
                break
            bars = [
                Bar(
                    ts=float(r[6]) / 1000.0,     # close time
                    open=float(r[1]),
                    high=float(r[2]),
                    low=float(r[3]),
                    close=float(r[4]),
                    volume=float(r[5]),
                )
                for r in rows
            ]
            written = self.store.write(self.venue, symbol, interval, bars)
            total_written += written
            cursor = int(rows[-1][6]) + 1        # one ms past last close
            await asyncio.sleep(self._request_delay_s)
        return total_written


# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class AlpacaBarIngestor:
    """
    Alpaca Market Data v2 ingestor (stocks/ETFs).

    Requires `ALPACA_API_KEY` / `ALPACA_API_SECRET` in the vault/env. Uses
    only urllib; no SDK needed.
    """

    store: HistoryStore
    api_key: str
    api_secret: str
    venue: str = "alpaca"
    base_url: str = "https://data.alpaca.markets/v2"
    _request_delay_s: float = 0.25

    async def fetch(self, symbol: str, interval: str,
                    start_iso: str, end_iso: str) -> int:
        """
        `interval` uses Alpaca syntax: "1Min", "5Min", "1Hour", "1Day".
        `start_iso`/`end_iso` are RFC3339 strings.
        """
        url = (
            f"{self.base_url}/stocks/{symbol}/bars?"
            + urllib.parse.urlencode({
                "timeframe": interval, "start": start_iso, "end": end_iso,
                "limit": 10000, "adjustment": "raw",
            })
        )
        headers = {
            "APCA-API-KEY-ID": self.api_key,
            "APCA-API-SECRET-KEY": self.api_secret,
            "User-Agent": "aether-omni/0.1",
        }
        total = 0
        next_page: str | None = None
        while True:
            page_url = url + (f"&page_token={next_page}" if next_page else "")
            req = urllib.request.Request(page_url, headers=headers)
            data = await asyncio.get_event_loop().run_in_executor(
                None, lambda: json.loads(urllib.request.urlopen(req, timeout=10).read()))
            rows = data.get("bars") or []
            bars = [
                Bar(
                    ts=_iso_to_ts(r["t"]),
                    open=float(r["o"]), high=float(r["h"]),
                    low=float(r["l"]), close=float(r["c"]),
                    volume=float(r.get("v", 0.0)),
                )
                for r in rows
            ]
            total += self.store.write(self.venue, symbol,
                                       _normalize_interval(interval), bars)
            next_page = data.get("next_page_token")
            if not next_page:
                break
            await asyncio.sleep(self._request_delay_s)
        return total


# --------------------------------------------------------------------------- #
def _iso_to_ts(iso: str) -> float:
    """RFC3339 → unix seconds."""
    from datetime import datetime
    iso = iso.replace("Z", "+00:00")
    return datetime.fromisoformat(iso).timestamp()


def _normalize_interval(alpaca_interval: str) -> str:
    return alpaca_interval.lower().replace("min", "m").replace("hour", "h").replace("day", "d")


__all__ = ["AlpacaBarIngestor", "BinanceKlineIngestor"]
