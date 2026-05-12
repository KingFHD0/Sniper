"""Brain end-to-end: features → strategies → ensemble → scorer."""

from __future__ import annotations

import numpy as np

from aether.ai.feature_pipeline import FEATURE_DIM, FeaturePipeline
from aether.ai.gbm_scorer import LightweightGBM
from aether.strategies.ensemble import EnsembleStrategy
from aether.strategies.order_flow import OrderFlowStrategy
from aether.strategies.samples import MomentumStrategy
from aether.strategies.volume_profile import VolumeProfileStrategy


def _candles(n: int = 300, drift: float = 0.0005) -> list[dict]:
    p = 100.0
    rng = np.random.default_rng(7)
    out = []
    for _ in range(n):
        p *= 1.0 + drift + rng.normal(0, 0.002)
        o = p * (1 + rng.normal(0, 0.0005))
        h = max(o, p) * (1 + abs(rng.normal(0, 0.0008)))
        l = min(o, p) * (1 - abs(rng.normal(0, 0.0008)))
        out.append({"symbol": "X", "market": "m", "open": o, "high": h,
                    "low": l, "close": p, "volume": float(abs(rng.normal(1.0, 0.3)))})
    return out


def test_feature_pipeline_produces_full_vector() -> None:
    pipe = FeaturePipeline()
    vec = None
    for c in _candles(200):
        vec = pipe.update(c)
    assert vec is not None
    assert vec.shape == (FEATURE_DIM,)
    assert np.isfinite(vec).all()
    assert (np.abs(vec) <= 5.0).all()  # clipped


def test_ensemble_aggregates_votes() -> None:
    e = EnsembleStrategy(strategies=[
        MomentumStrategy(), OrderFlowStrategy(), VolumeProfileStrategy(),
    ])
    emitted = 0
    for c in _candles(400, drift=0.001):
        s = e.on_candle(c)
        if s is not None:
            emitted += 1
            assert s.side in ("buy", "sell")
            assert 0.0 < s.confidence <= 1.0
    assert emitted > 0, "ensemble should emit at least once on a trending series"


def test_lightweight_gbm_fits_and_scores() -> None:
    rng = np.random.default_rng(42)
    x = rng.normal(0, 1, size=(500, FEATURE_DIM))
    # Synthetic label: first 3 features carry signal, rest is noise
    y = np.tanh(x[:, 0] * 0.8 + x[:, 1] * -0.5 + x[:, 2] * 0.3
                + rng.normal(0, 0.3, size=500))
    gbm = LightweightGBM(n_trees=30, max_depth=3).fit(x, y)
    preds = np.array([gbm.score(row) for row in x[:200]])
    assert (preds >= -1.0).all() and (preds <= 1.0).all()
    # Expect *some* correlation with labels on in-sample
    corr = float(np.corrcoef(preds, y[:200])[0, 1])
    assert corr > 0.2, f"weak correlation: {corr}"
