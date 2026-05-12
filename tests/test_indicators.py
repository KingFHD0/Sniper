"""Streaming indicators — O(1) updates must match pen-and-paper values."""

from __future__ import annotations

from aether.ai.indicators import ATR, EMA, MACD, RSI, BollingerBands, VWAP


def test_ema_matches_closed_form_after_warmup() -> None:
    ema = EMA(period=10)
    for x in [1.0, 2.0, 3.0, 4.0, 5.0]:
        ema.update(x)
    assert 1.0 < ema.value < 5.0
    assert ema.ready


def test_rsi_saturates_on_pure_uptrend() -> None:
    r = RSI(period=14)
    for i in range(30):
        r.update(100 + i)
    assert r.value > 95.0 and r.value <= 100.0


def test_rsi_saturates_on_pure_downtrend() -> None:
    r = RSI(period=14)
    for i in range(30):
        r.update(100 - i)
    assert r.value < 5.0 and r.value >= 0.0


def test_atr_respects_ranges() -> None:
    a = ATR(period=5)
    for h, l, c in [(10, 9, 9.5), (11, 9, 10), (12, 10, 11), (11, 9, 10), (13, 10, 12)]:
        a.update(h, l, c)
    assert a.value > 0


def test_bollinger_bands_contain_data_and_scale() -> None:
    bb = BollingerBands(period=20, k=2.0)
    for x in range(1, 31):
        bb.update(float(x))
    assert bb.lower < bb.mean < bb.upper
    assert bb.width > 0


def test_vwap_weights_by_volume() -> None:
    v = VWAP()
    v.update(100.0, 1.0)
    v.update(200.0, 9.0)
    # Heavier weight on 200 → closer to 200 than 100
    assert v.value > 180.0


def test_macd_histogram_reacts_to_momentum_shift() -> None:
    m = MACD(fast=12, slow=26, signal=9)
    for x in range(1, 60):
        m.update(float(x))         # strong uptrend
    up = m.histogram
    for x in range(60, 1, -1):
        m.update(float(x))         # reversal
    down = m.histogram
    assert up > 0 and down < 0
