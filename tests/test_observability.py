"""Prometheus + alert router."""

from __future__ import annotations

import asyncio

import pytest

from aether.monitoring.alerts import AlertRouter, LoggerSink, Severity
from aether.monitoring.prometheus import MetricRegistry


def test_registry_renders_exposition_format() -> None:
    r = MetricRegistry()
    r.inc("trading_fills_total", {"market": "binance", "side": "buy"})
    r.inc("trading_fills_total", {"market": "binance", "side": "buy"})
    r.inc("trading_fills_total", {"market": "binance", "side": "sell"})
    r.set("trading_equity_usd", 105000.0)
    out = r.render().decode()
    assert 'trading_fills_total{market="binance",side="buy"} 2' in out
    assert 'trading_equity_usd 105000' in out
    assert "# TYPE trading_fills_total counter" in out
    assert "# TYPE trading_equity_usd gauge" in out


@pytest.mark.asyncio
async def test_alert_router_rate_limits() -> None:
    router = AlertRouter(sinks=[LoggerSink()], window_seconds=60, max_per_window=2)
    assert await router.send(Severity.WARN, "k1", "t", "b")
    assert await router.send(Severity.WARN, "k1", "t", "b")
    assert not await router.send(Severity.WARN, "k1", "t", "b")   # rate limited
    assert await router.send(Severity.WARN, "k2", "t", "b")       # different key OK
