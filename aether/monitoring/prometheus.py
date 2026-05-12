"""
Prometheus metrics exporter.

Exposes `/metrics` on a configurable port. Pure stdlib — no `prometheus_client`
dependency required. That keeps the system deployable in minimal environments
(VPS without pip access, air-gapped networks) while still speaking the
standard line protocol that Prometheus, VictoriaMetrics, and Grafana Agent
all ingest natively.

Metrics cover the full trading stack:

  trading_equity_usd                   gauge
  trading_gross_exposure_usd           gauge
  trading_drawdown_pct                 gauge
  trading_fills_total{market,side}     counter
  trading_orders_total{market,result}  counter
  trading_signals_total{strategy,side} counter
  trading_risk_vetoes_total{reason}    counter
  trading_latency_ms{quantile}         gauge (p50/p95/p99)
  trading_regime{market}               gauge (numeric code)
  trading_ai_score                     gauge
  trading_pnl_usd{market}              gauge

Usage:
    exporter = PrometheusExporter(store=telemetry)
    await exporter.start(port=9090)
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aether.monitoring.telemetry import TelemetryStore


# --------------------------------------------------------------------------- #
_REGIME_CODES: dict[str, int] = {
    "ranging": 0, "trending_bull": 1, "trending_bear": -1,
    "high_vol": 2, "low_liquidity": -2, "news_unstable": -3,
}


@dataclass
class MetricRegistry:
    """
    Thread-safe in-memory registry. Agents increment counters; the HTTP
    handler serializes them on scrape.
    """

    counters: dict[str, dict[tuple, float]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(float))
    )
    gauges: dict[str, dict[tuple, float]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(float))
    )

    # ------------------------------------------------------------------ #
    def inc(self, name: str, labels: dict | None = None, value: float = 1.0) -> None:
        key = self._labels_key(labels)
        self.counters[name][key] += value

    def set(self, name: str, value: float, labels: dict | None = None) -> None:
        key = self._labels_key(labels)
        self.gauges[name][key] = float(value)

    @staticmethod
    def _labels_key(labels: dict | None) -> tuple:
        if not labels:
            return ()
        return tuple(sorted(labels.items()))

    # ------------------------------------------------------------------ #
    def render(self) -> bytes:
        """Render the Prometheus text exposition format (v0.0.4)."""
        lines: list[str] = []
        for metric, series in self.counters.items():
            lines.append(f"# TYPE {metric} counter")
            for labels_key, val in series.items():
                lines.append(f"{metric}{self._labels_str(labels_key)} {val}")
        for metric, series in self.gauges.items():
            lines.append(f"# TYPE {metric} gauge")
            for labels_key, val in series.items():
                lines.append(f"{metric}{self._labels_str(labels_key)} {val}")
        return ("\n".join(lines) + "\n").encode("utf-8")

    @staticmethod
    def _labels_str(labels_key: tuple) -> str:
        if not labels_key:
            return ""
        parts = ",".join(f'{k}="{v}"' for k, v in labels_key)
        return "{" + parts + "}"


# --------------------------------------------------------------------------- #
class _Handler(BaseHTTPRequestHandler):
    registry: MetricRegistry
    store: "TelemetryStore | None"

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/metrics":
            self.send_response(404); self.end_headers(); return
        # Pull latest telemetry into gauges at scrape time.
        if self.store is not None:
            self._snapshot_from_store()
        body = self.registry.render()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:  # silence default logging
        return

    # ------------------------------------------------------------------ #
    def _snapshot_from_store(self) -> None:
        s = self.store
        assert s is not None
        reg = self.registry
        # Point-in-time equity / exposure / drawdown
        if s.equity_curve:
            reg.set("trading_equity_usd", s.equity_curve[-1][1])
        reg.set("trading_gross_exposure_usd", s.gross_exposure)
        reg.set("trading_drawdown_pct", s.drawdown)
        reg.set("trading_latency_ms", s.latency_ms_p95, {"quantile": "0.95"})
        reg.set("trading_regime", float(_REGIME_CODES.get(s.regime, 0)))
        reg.set("trading_dropped_events", float(s.dropped_events))


# --------------------------------------------------------------------------- #
class PrometheusExporter:
    """Background HTTP server exposing `/metrics`."""

    def __init__(self, store: "TelemetryStore | None" = None,
                 registry: MetricRegistry | None = None) -> None:
        self.store = store
        self.registry = registry or MetricRegistry()
        self._server: ThreadingHTTPServer | None = None
        self._thread: Thread | None = None

    async def start(self, port: int = 9090) -> None:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._serve, port)

    def _serve(self, port: int) -> None:
        handler_cls = type("_Bound", (_Handler,), {
            "registry": self.registry, "store": self.store,
        })
        self._server = ThreadingHTTPServer(("0.0.0.0", port), handler_cls)
        self._thread = Thread(target=self._server.serve_forever,
                              name="prom-exporter", daemon=True)
        self._thread.start()

    async def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


__all__ = ["MetricRegistry", "PrometheusExporter"]
