"""NEURAL PULSE — live heartbeat of system throughput."""

from __future__ import annotations

import math
import time

import plotly.graph_objects as go
import streamlit as st

from aether.monitoring.telemetry import TelemetryStore
from aether.ui.theme import ACCENT, plotly_layout


def render_neural_pulse(telemetry: TelemetryStore) -> None:
    st.markdown(
        '<div class="aether-panel"><div class="aether-title">NEURAL · PULSE</div>',
        unsafe_allow_html=True,
    )
    # Generate a synthesized heartbeat based on fill rate.
    n = 240
    t0 = time.time()
    xs = [t0 - (n - i) * 0.05 for i in range(n)]
    base = 0.3 + 0.7 * min(1.0, len(telemetry.fills) / 50.0)
    ys = [
        base * math.sin(i * 0.35) +
        0.15 * math.sin(i * 1.7) +
        (0.25 if i % 23 == 0 else 0)
        for i in range(n)
    ]
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="lines",
        line=dict(color=ACCENT, width=1.8, shape="spline"),
        hoverinfo="skip",
    ))
    layout = plotly_layout()
    layout["height"] = 200
    layout["showlegend"] = False
    layout["xaxis"]["showticklabels"] = False
    layout["yaxis"]["showticklabels"] = False
    fig.update_layout(**layout)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.markdown(
        f'<div class="aether-sub">processing · signal flow · exec throughput · sync<br>'
        f'events captured · <b>{len(telemetry.fills)}</b> &nbsp; · &nbsp;'
        f'dropped · <b>{telemetry.dropped_events}</b></div></div>',
        unsafe_allow_html=True,
    )
