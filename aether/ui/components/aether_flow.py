"""AETHER-FLOW — a glowing real-time equity curve."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from aether.monitoring.telemetry import TelemetryStore
from aether.ui.theme import ACCENT, ACCENT_SOFT, plotly_layout


def render_aether_flow(telemetry: TelemetryStore) -> None:
    st.markdown(
        '<div class="aether-panel"><div class="aether-title">AETHER · FLOW</div>',
        unsafe_allow_html=True,
    )

    if not telemetry.equity_curve:
        st.markdown('<div class="aether-sub">awaiting flow…</div></div>',
                    unsafe_allow_html=True)
        return

    xs = [p[0] for p in telemetry.equity_curve]
    ys = [p[1] for p in telemetry.equity_curve]

    fig = go.Figure()
    # Glow base
    fig.add_trace(go.Scatter(
        x=xs, y=ys, mode="lines",
        line=dict(color=ACCENT_SOFT, width=6), opacity=0.18, hoverinfo="skip",
    ))
    # Primary neon-cyan stroke
    fig.add_trace(go.Scatter(
        x=xs, y=ys, mode="lines", name="Equity",
        line=dict(color=ACCENT, width=2.2, shape="spline", smoothing=0.8),
        fill="tozeroy",
        fillcolor="rgba(0, 229, 255, 0.06)",
        hovertemplate="<b>%{y:,.2f}</b><extra></extra>",
    ))
    layout = plotly_layout()
    layout["height"] = 340
    layout["showlegend"] = False
    fig.update_layout(**layout)

    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown("</div>", unsafe_allow_html=True)
