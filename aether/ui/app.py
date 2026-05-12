"""
AETHER-OMNI dashboard.

Apple meets Bloomberg. Tesla meets BlackRock. Jet-black, neon-cyan, glass.
Streamlit + Plotly, transparent charts, cinematic micro-animations.

The UI is a pure reader of `TelemetryStore`. It never reaches into agents
or the event bus directly.
"""

from __future__ import annotations

import random
import time

import streamlit as st

from aether.monitoring.telemetry import TelemetryStore
from aether.ui.components.aether_flow import render_aether_flow
from aether.ui.components.core_kpi import render_core_kpi
from aether.ui.components.live_intel import render_live_intel
from aether.ui.components.markets_grid import render_markets_grid
from aether.ui.components.neural_pulse import render_neural_pulse
from aether.ui.components.system_health import render_system_health
from aether.ui.theme import global_css
from config.settings import get_settings


# --------------------------------------------------------------------------- #
def _demo_telemetry() -> TelemetryStore:
    """
    In the dashboard-only process we populate a demo telemetry store so the
    cinematic experience is visible out of the box. In a multi-process
    deployment, the telemetry store lives in shared memory (Redis) and this
    function is replaced by a thin reader.
    """
    ts = st.session_state.get("telemetry")
    if ts is None:
        ts = TelemetryStore()
        equity = 100_000.0
        now = time.time()
        for i in range(600):
            equity *= 1.0 + random.gauss(0.0003, 0.002)
            ts.push_equity(now - (600 - i) * 60, equity)
        ts.regime = "trending_bull"
        ts.latency_ms_p95 = 18.4
        ts.gross_exposure = 27_500.0
        ts.drawdown = 0.032
        ts.win_rate = 0.58
        st.session_state["telemetry"] = ts
    else:
        last = ts.equity_curve[-1][1] if ts.equity_curve else 100_000.0
        ts.push_equity(time.time(), last * (1.0 + random.gauss(0.0001, 0.0015)))
    return ts


# --------------------------------------------------------------------------- #
def main() -> None:
    settings = get_settings()
    st.set_page_config(
        page_title="AETHER-OMNI",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(global_css(), unsafe_allow_html=True)

    telemetry = _demo_telemetry()

    # Hero
    st.markdown(
        f"""
        <div style="display:flex; align-items:center; justify-content:space-between;
                     margin: 10px 0 24px 0;">
          <div>
            <div class="aether-title">AETHER · OMNI</div>
            <div class="aether-hero">The Infinite Scalability Quant Ecosystem</div>
            <div class="aether-sub">
              mode · <b>{settings.mode}</b> &nbsp;|&nbsp;
              env · <b>{settings.env}</b> &nbsp;|&nbsp;
              regime · <b>{telemetry.regime}</b>
            </div>
          </div>
          <div class="aether-sub">
            <span class="aether-pulse"></span>&nbsp; LIVE TELEMETRY
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Row 1 — Flow + KPI
    left, right = st.columns([2.2, 1])
    with left:
        render_aether_flow(telemetry)
    with right:
        render_core_kpi(telemetry)

    # Row 2 — Pulse + Intel
    left2, right2 = st.columns([1.4, 1])
    with left2:
        render_neural_pulse(telemetry)
    with right2:
        render_live_intel(telemetry)

    # Row 3 — Multi-Market Grid
    market_view = [
        {
            "name": m.name,
            "kind": m.kind,
            "paper": m.paper,
            "active": m.enabled,
            "exposure": telemetry.gross_exposure * (m.capital_pct or 0.0),
            "utilization": min(0.9, (m.capital_pct or 0.0) * 1.5),
        }
        for m in settings.markets if m.enabled
    ]
    render_markets_grid(telemetry, market_view)

    # Row 4 — Health
    render_system_health(telemetry)

    # Smooth refresh — configurable from aether.yaml
    time.sleep(settings.ui.refresh_ms / 1000.0)
    st.rerun()


if __name__ == "__main__":
    main()
