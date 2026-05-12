"""LIVE MARKET INTELLIGENCE — minimalist live feed."""

from __future__ import annotations

import streamlit as st

from aether.monitoring.telemetry import TelemetryStore


def render_live_intel(telemetry: TelemetryStore) -> None:
    rows = [
        ("Market Regime", telemetry.regime.replace("_", " ").title()),
        ("Volatility State", "Elevated" if telemetry.regime == "high_vol" else "Nominal"),
        ("Exposure Level", f"${telemetry.gross_exposure:,.0f}"),
        ("Execution Status", "Armed" if telemetry.latency_ms_p95 < 80 else "Throttled"),
    ]
    items = "".join(
        f"""
        <div style="display:flex; justify-content:space-between;
                     padding: 10px 0; border-bottom: 1px solid var(--aether-border);">
          <div class="aether-kpi-label">{k}</div>
          <div style="color: var(--aether-text); font-weight: 500;">{v}</div>
        </div>
        """
        for k, v in rows
    )
    st.markdown(
        f"""
        <div class="aether-panel">
          <div class="aether-title">LIVE · INTELLIGENCE</div>
          {items}
        </div>
        """,
        unsafe_allow_html=True,
    )
