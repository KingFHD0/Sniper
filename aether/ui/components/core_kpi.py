"""CORE KPI PANEL — Growth, Drawdown, Win-Rate, Time-to-Target."""

from __future__ import annotations

import streamlit as st

from aether.monitoring.telemetry import TelemetryStore


def _kpi(label: str, value: str, delta: str | None = None, positive: bool = True) -> str:
    delta_cls = "aether-kpi-delta-pos" if positive else "aether-kpi-delta-neg"
    delta_html = f'<div class="{delta_cls}">{delta}</div>' if delta else ""
    return f"""
      <div class="aether-panel" style="margin-bottom:10px;">
        <div class="aether-kpi-label">{label}</div>
        <div class="aether-kpi-value">{value}</div>
        {delta_html}
      </div>
    """


def render_core_kpi(telemetry: TelemetryStore) -> None:
    growth = 0.0
    if len(telemetry.equity_curve) >= 2:
        first = telemetry.equity_curve[0][1]
        last = telemetry.equity_curve[-1][1]
        growth = (last / first - 1.0) * 100.0 if first else 0.0

    html = (
        _kpi("Total Growth", f"{growth:+.2f}%",
             delta="since session open", positive=growth >= 0)
        + _kpi("Drawdown", f"{telemetry.drawdown * 100:.2f}%",
               delta="rolling peak", positive=telemetry.drawdown < 0.05)
        + _kpi("Win-Rate Probability", f"{telemetry.win_rate * 100:.1f}%",
               delta="bayesian est.", positive=telemetry.win_rate >= 0.5)
        + _kpi("Time-to-Target", "∞" if growth <= 0 else f"{max(1, int(100 / max(growth, 0.01)))} sessions",
               delta="projected", positive=growth > 0)
    )
    st.markdown(html, unsafe_allow_html=True)
