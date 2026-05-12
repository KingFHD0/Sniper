# The AETHER Brain

> How the system actually thinks.

The AETHER brain is a pipeline, not a single model. Each layer has one job
and exposes a stable interface; you can replace any layer without touching
the others.

```
       Tick / Candle
              │
              ▼
  ┌───────────────────────┐
  │ FeaturePipeline (24f) │  ← streaming O(1) indicators
  └───────────┬───────────┘
              │ feature vector
              ▼
  ┌───────────────────────┐   ┌───────────────────────────┐
  │  Strategy Ensemble    │──▶│ Momentum                  │
  │  (weighted voters)    │──▶│ OrderFlow (CVD+absorption)│
  │                       │──▶│ VolumeProfile (POC/VAH)   │
  └───────────┬───────────┘   └───────────────────────────┘
              │ raw SignalEvent
              ▼
  ┌───────────────────────┐
  │  AIAgent + GBM Scorer │  ← squashes direction×confidence in [-1, 1]
  └───────────┬───────────┘
              │ SCORED_SIGNAL
              ▼
  ┌───────────────────────┐
  │  RiskAgent + Sizing   │  ← Kelly, ATR stops, cross-market budgets
  └───────────┬───────────┘
              │ OrderEvent
              ▼
        Execution
```

## Layer 1 — FeaturePipeline (24 features)

All streaming, O(1) per update, O(window) memory. Full list in
`aether/ai/feature_pipeline.py::FEATURE_NAMES`. Groups:

- **returns** — `ret_1, ret_5, ret_20, ret_50`
- **volatility** — `vol_20, vol_50, bb_width`
- **trend** — `ema_fast_gap, ema_slow_gap, ema_cross`
- **momentum** — `rsi, rsi_slope, macd, macd_hist, macd_slope`
- **mean reversion** — `bb_percent_b`, `vwap_gap`
- **microstructure** — `body_ratio, upper_wick, lower_wick`
- **scale** — `volume_z, atr_ratio`
- **regime** — `regime_vol, regime_drift`

All features are clipped to `[-5, 5]` so a single regime break cannot
destabilize downstream models.

## Layer 2 — Strategy Ensemble

Three complementary alphas vote. Each vote is weighted by the strategy's
recent win-rate (adaptive). Only emit when combined score ≥ 0.15.

| Strategy        | Signal basis                          | Best regime       |
|-----------------|---------------------------------------|-------------------|
| Momentum        | rolling return breakout               | trending          |
| Order Flow      | CVD + absorption (large-size z-score) | accumulating      |
| Volume Profile  | POC / VAH / VAL mean-reversion        | ranging / balanced|

To add a new strategy: implement `on_candle()` returning a `StrategySignal`,
append it to the ensemble list. The ensemble handles voting and weighting.

## Layer 3 — GBM Scorer

`AIAgent` auto-loads `state/models/scorer.pkl` if present.

- **LightweightGBM** — numpy-only, built in-repo. Run `make train` to
  produce a baseline from paper-market replay.
- **SklearnGBMScorer** — drop-in if you install scikit-learn or LightGBM.
- **Hot-swap** — overwrite the pickle and restart; no code changes.

The scorer output in `[-1, 1]` is blended into the strategy's confidence:

```
adjusted_conf = clip(raw_conf * (1 + aligned_score * 0.6), 0, 1)
```

Where `aligned_score = +score for buy, -score for sell`. This lets the
model sharpen or dampen strategy conviction — never override direction
by itself.

## Layer 4 — RiskAgent

Unchanged in contract; now sees a higher-quality confidence. Kelly sizing
scales naturally with better signals, ATR stops stay dynamic, and
cross-market budgets enforce portfolio sanity.

## Training a new model

```bash
make train                              # runs scripts/train_scorer.py
# → fits LightweightGBM on paper-market replay
# → saves to state/models/scorer.pkl
make multi                              # AIAgent loads it on next boot
```

To train on real historical data instead, replace the `PaperMarketEngine`
in `scripts/train_scorer.py` with a historical tick feed (CSV, Parquet,
or a real driver replaying a date range).
