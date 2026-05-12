"""MARKETS GRID — one card per enabled market with live status + exposure."""

from __future__ import annotations

import streamlit as st

from aether.monitoring.telemetry import TelemetryStore


def _market_card(name: str, kind: str, mode: str, exposure: float,
                 utilization: float, active: bool) -> str:
    status_color = "var(--aether-success)" if active else "var(--aether-muted)"
    mode_badge = "PAPER" if mode == "paper" else "LIVE"
    mode_color = "var(--aether-accent)" if mode == "paper" else "var(--aether-danger)"
    bar_width = max(2.0, min(100.0, utilization * 100.0))
    return f"""
      <div class="aether-panel" style="min-width: 260px; flex: 1;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <div class="aether-kpi-label">{kind}</div>
          <div style="font-size: 0.7rem; letter-spacing: 0.2em;
                       color: {mode_color}; font-weight: 600;">{mode_badge}</div>
        </div>
        <div style="font-size: 1.25rem; font-weight: 500; margin-top: 4px;
                     color: var(--aether-text);">{name}</div>
        <div style="display:flex; align-items:center; gap:10px; margin-top: 10px;">
          <span style="display:inline-block; width:8px; height:8px; border-radius:50%;
                        background: {status_color};
                        box-shadow: 0 0 8px {status_color};"></span>
          <span class="aether-sub">{'active' if active else 'idle'}</span>
        </div>
        <div class="aether-sub" style="margin-top: 12px;">
          exposure · <b style="color:var(--aether-text);">${exposure:,.0f}</b>
          &nbsp;·&nbsp; util · <b style="color:var(--aether-text);">{utilization*100:.0f}%</b>
        </div>
        <div style="height: 4px; margin-top: 8px; border-radius: 2px;
                     background: rgba(255,255,255,0.06); overflow: hidden;">
          <div style="height: 100%; width: {bar_width}%;
                       background: linear-gradient(90deg,
                         var(--aether-accent), transparent);"></div>
        </div>
      </div>
    """


def render_markets_grid(telemetry: TelemetryStore, markets: list[dict]) -> None:
    """Render one card per configured market.

    `markets` is a list of {name, kind, paper, capital_pct, exposure}.
    """
    st.markdown('<div class="aether-title">MARKETS · MULTI-VENUE</div>',
                unsafe_allow_html=True)
    if not markets:
        st.markdown('<div class="aether-sub">no markets configured…</div>',
                    unsafe_allow_html=True)
        return

    cards = "".join(
        _market_card(
            name=m["name"],
            kind=m["kind"].replace("_", " ").title(),
            mode="paper" if m.get("paper", True) else "live",
            exposure=float(m.get("exposure", 0.0)),
            utilization=float(m.get("utilization", 0.0)),
            active=bool(m.get("active", True)),
        )
        for m in markets
    )
    st.markdown(
        f'<div style="display:flex; gap:14px; flex-wrap:wrap;">{cards}</div>',
        unsafe_allow_html=True,
    )
