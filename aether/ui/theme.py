"""AETHER-NOIR theme tokens. Single source of truth for colors + CSS."""

from __future__ import annotations

BACKGROUND = "#000000"
SURFACE = "#08090B"
PANEL = "rgba(14, 16, 20, 0.72)"
BORDER = "rgba(0, 229, 255, 0.12)"
GRID = "rgba(255, 255, 255, 0.06)"
TEXT = "#E8EEF2"
MUTED = "#6B7280"
ACCENT = "#00E5FF"           # neon cyan
ACCENT_SOFT = "#38FFF0"
DANGER = "#FF3B5C"
SUCCESS = "#00FFA3"

FONT_FAMILY = (
    '"Inter", "SF Pro Display", "Segoe UI", -apple-system, '
    'BlinkMacSystemFont, "Helvetica Neue", sans-serif'
)


def global_css() -> str:
    """Global CSS injected once per page."""
    return f"""
    <style>
      :root {{
        --aether-bg: {BACKGROUND};
        --aether-surface: {SURFACE};
        --aether-panel: {PANEL};
        --aether-border: {BORDER};
        --aether-text: {TEXT};
        --aether-muted: {MUTED};
        --aether-accent: {ACCENT};
        --aether-danger: {DANGER};
        --aether-success: {SUCCESS};
      }}

      html, body, [data-testid="stAppViewContainer"] {{
        background: radial-gradient(1200px 600px at 20% -10%,
                     rgba(0,229,255,0.08), transparent 60%),
                    radial-gradient(900px 500px at 90% 110%,
                     rgba(0,229,255,0.05), transparent 60%),
                    var(--aether-bg) !important;
        color: var(--aether-text) !important;
        font-family: {FONT_FAMILY};
        letter-spacing: 0.01em;
      }}
      [data-testid="stHeader"] {{ background: transparent !important; }}
      section[data-testid="stSidebar"] {{ background: {SURFACE} !important;
                                          border-right: 1px solid var(--aether-border); }}

      .aether-panel {{
        background: var(--aether-panel);
        border: 1px solid var(--aether-border);
        border-radius: 14px;
        padding: 18px 20px;
        backdrop-filter: blur(12px) saturate(130%);
        -webkit-backdrop-filter: blur(12px) saturate(130%);
        box-shadow: 0 0 0 1px rgba(0,229,255,0.04) inset,
                    0 20px 60px rgba(0,0,0,0.55);
        transition: border-color 200ms ease, transform 200ms ease;
      }}
      .aether-panel:hover {{ border-color: rgba(0,229,255,0.28); }}

      .aether-kpi-label {{
        font-size: 0.72rem; letter-spacing: 0.18em;
        text-transform: uppercase; color: var(--aether-muted);
      }}
      .aether-kpi-value {{
        font-size: 2.1rem; font-weight: 600; color: var(--aether-text);
        margin-top: 4px;
      }}
      .aether-kpi-delta-pos {{ color: var(--aether-success); font-weight: 500; }}
      .aether-kpi-delta-neg {{ color: var(--aether-danger);  font-weight: 500; }}

      .aether-title {{
        font-size: 0.78rem; letter-spacing: 0.28em;
        text-transform: uppercase; color: var(--aether-accent);
        margin-bottom: 6px;
      }}
      .aether-hero {{
        font-size: 2.4rem; font-weight: 300; letter-spacing: 0.02em;
        color: var(--aether-text);
      }}
      .aether-sub  {{ color: var(--aether-muted); font-size: 0.92rem; }}

      .aether-pulse {{
        display: inline-block; width: 10px; height: 10px; border-radius: 50%;
        background: var(--aether-accent);
        box-shadow: 0 0 10px var(--aether-accent), 0 0 24px var(--aether-accent);
        animation: aether-pulse 1.6s ease-in-out infinite;
      }}
      @keyframes aether-pulse {{
        0%,100% {{ opacity: 1; transform: scale(1); }}
        50%    {{ opacity: 0.4; transform: scale(0.85); }}
      }}

      [data-testid="stMetricValue"] {{ color: var(--aether-text) !important; }}
      [data-testid="stMetricLabel"] {{ color: var(--aether-muted) !important;
                                        letter-spacing: 0.18em; text-transform: uppercase;
                                        font-size: 0.7rem !important; }}
    </style>
    """


def plotly_layout() -> dict:
    """Shared Plotly layout for the dark, transparent AETHER aesthetic."""
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=TEXT, size=12),
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, color=MUTED),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, color=MUTED),
        hoverlabel=dict(bgcolor="#111", bordercolor=ACCENT, font=dict(color=TEXT)),
    )
