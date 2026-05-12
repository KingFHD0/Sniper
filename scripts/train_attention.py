"""
Train the AttentionScorer (hyperbrain) on historical bars.

Pulls bars from HistoryStore (or the paper simulator if no history exists),
runs each candle through FeaturePipeline, assembles overlapping sequences,
labels them with forward returns, and fits AttentionScorer.

The resulting model is saved to state/models/scorer.pkl — the AIAgent
auto-loads it at boot with zero code changes.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

import numpy as np

from aether.ai.attention_scorer import AttentionScorer, save_scorer
from aether.ai.feature_pipeline import FEATURE_DIM, FeaturePipeline
from aether.data.candle_aggregator import CandleAggregator
from aether.data.history_store import Bar, HistoryStore
from aether.drivers.paper_core import PaperMarketEngine


SEQ_LEN = 64
FORWARD_K = 5


async def _collect_from_paper(seconds: float, symbols: tuple[str, ...]) -> list[list[float]]:
    """Fallback: stream paper ticks → OHLCV rows."""
    engine = PaperMarketEngine(symbols=symbols, volatility=0.0012, seed=7)
    agg = CandleAggregator(intervals=["1s"])
    rows: list[list[float]] = []
    start = time.time()
    async for tick in engine.stream_ticks():
        for c in agg.consume(tick):
            rows.append([c.close])                    # per-symbol sequence needs more care → use below
        if time.time() - start > seconds:
            break
    return rows


def _build_sequences_for_symbol(closes_ohlcv: list[Bar]) -> tuple[np.ndarray, np.ndarray]:
    """Turn an ordered list of Bars for ONE symbol into (sequences, labels)."""
    pipe = FeaturePipeline()
    vectors: list[np.ndarray] = []
    closes: list[float] = []
    for b in closes_ohlcv:
        v = pipe.update({
            "symbol": "X", "open": b.open, "high": b.high,
            "low": b.low, "close": b.close, "volume": b.volume,
        })
        if v is None:
            continue
        vectors.append(v); closes.append(b.close)
    if len(vectors) < SEQ_LEN + FORWARD_K:
        return np.empty((0, SEQ_LEN, FEATURE_DIM)), np.empty((0,))

    X_list = []; y_list = []
    for i in range(SEQ_LEN - 1, len(vectors) - FORWARD_K):
        window = vectors[i - SEQ_LEN + 1 : i + 1]   # (SEQ_LEN, F)
        r = closes[i + FORWARD_K] / closes[i] - 1.0
        X_list.append(np.stack(window, axis=0))
        y_list.append(max(-0.05, min(0.05, r * 100.0)))
    return np.asarray(X_list, dtype=np.float64), np.asarray(y_list, dtype=np.float64)


def _load_from_history() -> tuple[np.ndarray, np.ndarray]:
    store = HistoryStore()
    X_parts: list[np.ndarray] = []; y_parts: list[np.ndarray] = []
    found_any = False
    for key, rows in store.stats().items():
        venue, symbol, interval = key.split("/")
        if rows < SEQ_LEN + FORWARD_K + 30:
            continue
        bars = list(store.read(venue, symbol, interval))
        X, y = _build_sequences_for_symbol(bars)
        if X.shape[0] > 0:
            X_parts.append(X); y_parts.append(y); found_any = True
            print(f"[train]  {key}: {X.shape[0]} sequences")
    if not found_any:
        return np.empty((0, SEQ_LEN, FEATURE_DIM)), np.empty((0,))
    return np.vstack(X_parts), np.concatenate(y_parts)


async def _synthesize_from_paper_fallback() -> tuple[np.ndarray, np.ndarray]:
    """If there's no history yet, synthesize from the paper engine."""
    symbols = ("BTCUSDT", "ETHUSDT", "SPY", "EURUSD")
    engine = PaperMarketEngine(symbols=symbols, volatility=0.0012, seed=11)
    agg = CandleAggregator(intervals=["1s"])
    per_symbol: dict[str, list[Bar]] = {s: [] for s in symbols}
    start = time.time()
    async for tick in engine.stream_ticks():
        for c in agg.consume(tick):
            per_symbol[c.symbol].append(Bar(
                ts=c.close_time, open=c.open, high=c.high,
                low=c.low, close=c.close, volume=c.volume,
            ))
        if time.time() - start > 20.0:
            break

    X_parts: list[np.ndarray] = []; y_parts: list[np.ndarray] = []
    for sym, bars in per_symbol.items():
        X, y = _build_sequences_for_symbol(bars)
        if X.shape[0] > 0:
            X_parts.append(X); y_parts.append(y)
            print(f"[train]  paper:{sym}: {X.shape[0]} sequences")
    if not X_parts:
        return np.empty((0, SEQ_LEN, FEATURE_DIM)), np.empty((0,))
    return np.vstack(X_parts), np.concatenate(y_parts)


def main() -> None:
    print("[train] gathering sequences…")
    X, y = _load_from_history()
    if X.shape[0] < 500:
        print("[train] insufficient history — falling back to paper simulator")
        X, y = asyncio.run(_synthesize_from_paper_fallback())
    if X.shape[0] < 100:
        print("[train] still not enough data; ingest history or run longer.")
        return

    print(f"[train] dataset: X={X.shape}, y={y.shape}")
    print("[train] fitting AttentionScorer (numpy) …")
    scorer = AttentionScorer(
        seq_len=SEQ_LEN, n_features=FEATURE_DIM,
        hidden=FEATURE_DIM, lr=0.008, n_epochs=60,
    ).fit(X, y)

    preds = np.array([scorer.score(X[i]) for i in range(min(500, X.shape[0]))])
    ref = y[:preds.size]
    corr = float(np.corrcoef(preds, ref)[0, 1]) if np.std(preds) > 0 else 0.0
    print(f"[train] in-sample corr(score, label) = {corr:+.3f}")

    out = Path("state/models/scorer.pkl")
    save_scorer(scorer, out)
    print(f"[train] saved -> {out}")


if __name__ == "__main__":
    main()
