"""
Historical candle storage.

A tiny, dependency-free persistence layer for OHLCV bars. Saves to Parquet
via pyarrow when available (fast, columnar, typed); falls back to CSV.gz
otherwise so the module works on a bare sandbox without pip access.

On-disk layout:
    state/history/<venue>/<symbol>/<interval>.parquet   (or .csv.gz)

Every row is an immutable bar: (ts, open, high, low, close, volume).
Append-only semantics — newer fetches merge without rewriting the past.
"""

from __future__ import annotations

import csv
import gzip
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


@dataclass(slots=True, frozen=True)
class Bar:
    """A single historical OHLCV bar."""

    ts: float                 # unix seconds at bar close
    open: float
    high: float
    low: float
    close: float
    volume: float

    def as_row(self) -> tuple[float, ...]:
        return (self.ts, self.open, self.high, self.low, self.close, self.volume)


_COLUMNS: tuple[str, ...] = ("ts", "open", "high", "low", "close", "volume")


class HistoryStore:
    """
    Read/write OHLCV bars by (venue, symbol, interval).

    Prefers Parquet when pyarrow is installed; otherwise CSV.gz. The public
    interface is identical so callers don't know which backend is live.
    """

    def __init__(self, root: str | Path = "state/history") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._use_parquet = self._has_pyarrow()

    # ------------------------------------------------------------------ #
    @staticmethod
    def _has_pyarrow() -> bool:
        try:
            import pyarrow  # noqa: F401
            import pyarrow.parquet  # noqa: F401
            return True
        except ImportError:
            return False

    # ------------------------------------------------------------------ #
    def path_for(self, venue: str, symbol: str, interval: str) -> Path:
        ext = "parquet" if self._use_parquet else "csv.gz"
        p = self.root / venue / symbol / f"{interval}.{ext}"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    # ------------------------------------------------------------------ #
    def write(self, venue: str, symbol: str, interval: str,
              bars: Sequence[Bar]) -> int:
        """Append `bars` to storage, deduped by timestamp. Returns rows written."""
        if not bars:
            return 0
        existing = list(self.read(venue, symbol, interval))
        merged = self._merge_dedupe(existing, bars)
        path = self.path_for(venue, symbol, interval)
        if self._use_parquet:
            self._write_parquet(path, merged)
        else:
            self._write_csv_gz(path, merged)
        return len(merged) - len(existing)

    def read(self, venue: str, symbol: str, interval: str) -> Iterable[Bar]:
        path = self.path_for(venue, symbol, interval)
        if not path.exists():
            return []
        return (self._read_parquet(path) if self._use_parquet
                else self._read_csv_gz(path))

    def stats(self) -> dict[str, int]:
        """Return {"<venue>/<symbol>/<interval>": row_count, ...}."""
        out: dict[str, int] = {}
        for venue_dir in self.root.iterdir():
            if not venue_dir.is_dir():
                continue
            for sym_dir in venue_dir.iterdir():
                if not sym_dir.is_dir():
                    continue
                for f in sym_dir.iterdir():
                    # Strip all suffixes (".csv.gz" -> "1m")
                    interval = f.name.split(".")[0]
                    key = f"{venue_dir.name}/{sym_dir.name}/{interval}"
                    out[key] = sum(1 for _ in self.read(
                        venue_dir.name, sym_dir.name, interval))
        return out

    # ------------------------------------------------------------------ #
    @staticmethod
    def _merge_dedupe(old: list[Bar], new: Sequence[Bar]) -> list[Bar]:
        combined: dict[float, Bar] = {b.ts: b for b in old}
        for b in new:
            combined[b.ts] = b       # newer fetch wins on conflict
        return sorted(combined.values(), key=lambda b: b.ts)

    # ------------------------ Parquet backend ------------------------- #
    @staticmethod
    def _write_parquet(path: Path, bars: list[Bar]) -> None:
        import pyarrow as pa
        import pyarrow.parquet as pq

        cols = list(zip(*(b.as_row() for b in bars))) if bars else [[]] * 6
        table = pa.table({name: cols[i] for i, name in enumerate(_COLUMNS)})
        pq.write_table(table, path, compression="snappy")

    @staticmethod
    def _read_parquet(path: Path) -> list[Bar]:
        import pyarrow.parquet as pq

        table = pq.read_table(path)
        rows = table.to_pylist()
        return [Bar(ts=r["ts"], open=r["open"], high=r["high"],
                    low=r["low"], close=r["close"], volume=r["volume"])
                for r in rows]

    # ------------------------ CSV.gz backend -------------------------- #
    @staticmethod
    def _write_csv_gz(path: Path, bars: list[Bar]) -> None:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(_COLUMNS)
        for b in bars:
            w.writerow(b.as_row())
        with gzip.open(path, "wb") as fh:
            fh.write(buf.getvalue().encode("utf-8"))

    @staticmethod
    def _read_csv_gz(path: Path) -> list[Bar]:
        with gzip.open(path, "rt") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if header != list(_COLUMNS):
                return []
            return [
                Bar(ts=float(r[0]), open=float(r[1]), high=float(r[2]),
                    low=float(r[3]), close=float(r[4]), volume=float(r[5]))
                for r in reader
            ]


__all__ = ["Bar", "HistoryStore"]
