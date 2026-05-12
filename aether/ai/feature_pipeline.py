"""
Institutional feature pipeline.

24 streaming features spanning:
  - returns family (multi-horizon)
  - volatility regime (realized + Bollinger width)
  - momentum (RSI, MACD histogram)
  - mean-reversion (%B, distance from EMAs)
  - volume microstructure (z-score, VWAP gap)
  - candle microstructure (body ratio, upper/lower wicks)

Every feature is O(1) per update via the streaming indicators. Output is a
numpy vector suitable for any scorer (linear, tree, transformer).

Clipping + z-normalization keeps downstream models stable even when a new
regime arrives (crypto flash crash, FX news spike, earnings).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from .indicators import ATR, EMA, MACD, RSI, BollingerBands, RollingStats


FEATURE_NAMES: tuple[str, ...] = (
    "ret_1", "ret_5", "ret_20", "ret_50",                  # returns
    "vol_20", "vol_50", "bb_width",                        # volatility
    "ema_fast_gap", "ema_slow_gap", "ema_cross",           # trend
    "rsi", "rsi_slope",                                    # momentum osc
    "macd", "macd_hist", "macd_slope",                     # momentum
    "bb_percent_b",                                        # mean reversion
    "vwap_gap",                                            # value
    "body_ratio", "upper_wick", "lower_wick",              # microstructure
    "volume_z", "atr_ratio",                               # scale
    "regime_vol", "regime_drift",                          # regime proxies
)
FEATURE_DIM = len(FEATURE_NAMES)


@dataclass
class FeaturePipeline:
    """Stateful per-symbol or per-market feature vector producer."""

    window: int = 256
    _closes: deque[float] = field(default_factory=lambda: deque(maxlen=512))
    _volumes: deque[float] = field(default_factory=lambda: deque(maxlen=512))

    # Indicators
    _ema_fast: EMA = field(default_factory=lambda: EMA(period=12))
    _ema_slow: EMA = field(default_factory=lambda: EMA(period=50))
    _rsi: RSI = field(default_factory=lambda: RSI(period=14))
    _macd: MACD = field(default_factory=lambda: MACD(12, 26, 9))
    _bb: BollingerBands = field(default_factory=lambda: BollingerBands(period=20, k=2.0))
    _atr: ATR = field(default_factory=lambda: ATR(period=14))
    _vol_stats: RollingStats = field(default_factory=lambda: RollingStats(period=20))
    _macd_prev: float = 0.0
    _rsi_prev: float = 50.0
    _vwap_num: float = 0.0
    _vwap_den: float = 0.0

    # ------------------------------------------------------------------ #
    def update(self, candle: dict) -> np.ndarray | None:
        close = float(candle.get("close", 0.0))
        if close <= 0:
            return None
        open_ = float(candle.get("open", close))
        high = float(candle.get("high", close))
        low = float(candle.get("low", close))
        volume = float(candle.get("volume", 0.0))

        self._closes.append(close)
        self._volumes.append(volume)

        self._ema_fast.update(close); self._ema_slow.update(close)
        prev_rsi = self._rsi.value; self._rsi.update(close)
        prev_macd = self._macd.macd; self._macd.update(close)
        self._bb.update(close); self._atr.update(high, low, close)
        self._vol_stats.update(volume)
        self._vwap_num += close * volume; self._vwap_den += volume

        if len(self._closes) < 32:
            return None

        closes = np.asarray(self._closes, dtype=np.float64)
        returns = np.diff(np.log(np.clip(closes, 1e-9, None)))
        r1 = float(returns[-1])
        r5 = float(returns[-5:].mean())
        r20 = float(returns[-20:].mean())
        r50 = float(returns[-50:].mean()) if len(returns) >= 50 else r20
        v20 = float(returns[-20:].std(ddof=0))
        v50 = float(returns[-50:].std(ddof=0)) if len(returns) >= 50 else v20

        ema_fast_gap = (close / self._ema_fast.value - 1.0) if self._ema_fast.ready else 0.0
        ema_slow_gap = (close / self._ema_slow.value - 1.0) if self._ema_slow.ready else 0.0
        ema_cross = 1.0 if self._ema_fast.value > self._ema_slow.value else -1.0

        rsi_val = (self._rsi.value - 50.0) / 50.0
        rsi_slope = (self._rsi.value - prev_rsi) / 100.0

        bb_pct = self._bb.percent_b(close) if self._bb.ready else 0.5
        macd_val = self._macd.macd / close
        macd_hist = self._macd.histogram / close
        macd_slope = (self._macd.macd - prev_macd) / close

        vwap = (self._vwap_num / self._vwap_den) if self._vwap_den > 0 else close
        vwap_gap = close / vwap - 1.0

        rng = max(high - low, 1e-9)
        body_ratio = (close - open_) / rng
        upper_wick = (high - max(open_, close)) / rng
        lower_wick = (min(open_, close) - low) / rng

        vol_mean, vol_std = self._vol_stats.mean, self._vol_stats.std
        volume_z = (volume - vol_mean) / vol_std if vol_std > 0 else 0.0
        atr_ratio = self._atr.value / close if self._atr.value > 0 else 0.0
        regime_vol = v20 / (v50 + 1e-9) - 1.0
        regime_drift = r20 / (v20 + 1e-9)

        vec = np.array([
            r1, r5, r20, r50,
            v20, v50, self._bb.width,
            ema_fast_gap, ema_slow_gap, ema_cross,
            rsi_val, rsi_slope,
            macd_val, macd_hist, macd_slope,
            bb_pct,
            vwap_gap,
            body_ratio, upper_wick, lower_wick,
            volume_z, atr_ratio,
            regime_vol, regime_drift,
        ], dtype=np.float64)
        # Clip extreme values so a single tick spike can't destabilize models
        return np.clip(vec, -5.0, 5.0)
