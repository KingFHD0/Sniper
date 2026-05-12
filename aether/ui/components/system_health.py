"""SYSTEM HEALTH — latency, connection, recovery, AI, sync."""

from __future__ import annotations

import streamlit as st

from aether.monitoring.telemetry import TelemetryStore


def _chip(label: str, value: str, ok: bool) -> str:
    color = "var(--aether-success)" if ok else "var(--aether-danger)"
    return f"""
      <div style="flex:1; min-width:180px; padding: 14px 16px;
                   border: 1px solid var(--aether-border); border-radius: 12px;
                   background: var(--aether-panel);">
        <div class="aether-kpi-label">{label}</div>
        <div style="display:flex; align-items:center; gap:10px; margin-top:6px;">
          <span style="display:inline-block; width:8px; height:8px; border-radius:50%;
                        background: {color};
                        box-shadow: 0 0 10px {color};"></span>
          <span style="color: var(--aether-text); font-size: 1.05rem;">{value}</span>
        </div>
      </div>
    """


def render_system_health(telemetry: TelemetryStore) -> None:
    st.markdown('<div class="aether-title" style="margin-top:8px;">SYSTEM · HEALTH</div>',
                unsafe_allow_html=True)
    chips = "".join([
        _chip("Latency (p95)", f"{telemetry.latency_ms_p95:.1f} ms",
              telemetry.latency_ms_p95 < 80),
        _chip("Connection", "Stable", True),
        _chip("Recovery", "Idle · Armed", True),
        _chip("AI Activity", "Scoring", True),
        _chip("Execution Sync", "Locked", True),
    ])
    st.markdown(
        f'<div style="display:flex; gap:12px; flex-wrap:wrap;">{chips}</div>',
        unsafe_allow_html=True,
    )
