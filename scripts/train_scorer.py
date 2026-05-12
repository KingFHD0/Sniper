"""
Train the Gradient Boosting signal scorer on historical (or simulated) data.

The script:
  1. replays ticks through a fresh EventBus + MarketDataAgent
  2. for every candle that closes, captures the feature vector
  3. labels each sample with the *forward* return of the next k candles
  4. fits LightweightGBM (numpy-only) and pickles it to state/models/

The output is loaded by AIAgent at boot via `aether.ai.gbm_scorer.load_scorer`.
"""

from __future__ import annotations

import pickle
import time
from pathlib import Path

import numpy as np

from aether.ai.feature_pipeline import FEATURE_DIM, FeaturePipeline
from aether.ai.gbm_scorer import LightweightGBM
from aether.drivers.paper_core import PaperMarketEngine
from aether.data.candle_aggregator import CandleAggregator


async def _collect(seconds: float, symbols: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
    import asyncio
    engine = PaperMarketEngine(symbols=symbols, volatility=0.0012, seed=7)
    agg = CandleAggregator(intervals=["1s"])
    pipe = FeaturePipeline()
    samples: list[np.ndarray] = []
    labels_future: list[float] = []
    closes: list[float] = []
    FORWARD_K = 5

    async def drive() -> None:
        start = time.time()
        async for tick in engine.stream_ticks():
            for c in agg.consume(tick):
                vec = pipe.update({
                    "symbol": c.symbol, "open": c.open, "high": c.high,
                    "low": c.low, "close": c.close, "volume": c.volume,
                })
                if vec is None:
                    continue
                samples.append(vec)
                closes.append(c.close)
                if len(closes) > FORWARD_K:
                    # forward return in normalized units
                    r = closes[-1] / closes[-1 - FORWARD_K] - 1.0
                    labels_future.append(max(-0.05, min(0.05, r * 100)))
            if time.time() - start > seconds:
                break
    await drive()
    # Drop last FORWARD_K samples (no forward label for them)
    x = np.vstack(samples[: len(labels_future)]) if labels_future else np.zeros((0, FEATURE_DIM))
    y = np.asarray(labels_future, dtype=np.float64)
    return x, y


def main() -> None:
    import asyncio
    print("[train] collecting streaming samples (paper simulator) …")
    x, y = asyncio.run(_collect(seconds=12.0,
                                 symbols=("BTCUSDT", "ETHUSDT", "SPY", "EURUSD")))
    print(f"[train] dataset: X={x.shape}, y={y.shape}")
    if x.shape[0] < 200:
        print("[train] insufficient data — produce more seconds and re-run.")
        return

    print("[train] fitting LightweightGBM …")
    gbm = LightweightGBM(n_trees=60, max_depth=3, learning_rate=0.08).fit(x, y)

    preds = np.array([gbm.score(row) for row in x])
    corr = float(np.corrcoef(preds, y)[0, 1]) if np.std(preds) > 0 else 0.0
    print(f"[train] in-sample correlation(score, label) = {corr:+.3f}")

    out_dir = Path("state/models"); out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "scorer.pkl"
    with path.open("wb") as fh:
        pickle.dump(gbm, fh)
    print(f"[train] saved -> {path}")


if __name__ == "__main__":
    main()
