"""
Configuration-driven settings for AETHER-OMNI.

All runtime behavior flows from `config/aether.yaml` merged with environment
variables. There are no hardcoded lot sizes, no magic constants, no baked-in
broker choices. Every module receives its typed configuration via dependency
injection.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# --------------------------------------------------------------------------- #
# Typed configuration sections
# --------------------------------------------------------------------------- #


class RiskConfig(BaseModel):
    """Wealth-preservation parameters. Risk is the primary system."""

    equity_risk_per_trade_pct: float = Field(
        0.005, ge=0.0, le=0.05,
        description="Fraction of equity risked per trade. Dynamic, never static lots.",
    )
    max_daily_loss_pct: float = Field(0.02, ge=0.0, le=0.2)
    max_drawdown_pct: float = Field(0.15, ge=0.0, le=0.5)
    atr_stop_multiplier: float = 2.5
    kelly_fraction_cap: float = 0.25
    kill_switch_drawdown_pct: float = 0.25
    global_gross_cap: float = 1.5
    correlation_group_cap_pct: float = 0.60


class MarketEntry(BaseModel):
    """A single trading venue entry from aether.yaml."""

    name: str
    kind: str
    driver: str
    enabled: bool = True
    paper: bool = True
    capital_pct: float = Field(0.0, ge=0.0, le=1.0)
    symbols: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class ExecutionConfig(BaseModel):
    """Institutional execution parameters."""

    default_order_type: str = "market"
    slippage_tolerance_bps: float = 3.0
    max_retries: int = 5
    retry_backoff_seconds: float = 0.25
    latency_budget_ms: float = 50.0


class DataConfig(BaseModel):
    """Market data feed and storage."""

    buffer_size: int = 100_000
    candle_intervals: list[str] = ["1s", "1m", "5m", "1h"]
    desync_threshold_ms: float = 500.0


class PortfolioConfig(BaseModel):
    max_concurrent_positions: int = 12
    correlation_exposure_cap: float = 0.35
    sector_exposure_cap: float = 0.50


class AIConfig(BaseModel):
    enabled: bool = True
    feature_window: int = 256
    regime_model: str = "default"
    signal_scorer: str = "linear"


class UIConfig(BaseModel):
    theme: str = "aether-noir"
    refresh_ms: int = 1000
    show_debug: bool = False


class BusConfig(BaseModel):
    """Event bus transport selection. Defaults to in-process asyncio bus."""

    backend: str = "inprocess"           # inprocess | redis | nats
    url: str | None = None
    queue_size: int = 10_000


class RecoveryConfig(BaseModel):
    snapshot_interval_seconds: float = 30.0
    snapshot_dir: str = "state/snapshots"


class SecurityConfig(BaseModel):
    vault_key_env: str = "AETHER_VAULT_KEY"
    audit_log_path: str = "state/audit.log"


# --------------------------------------------------------------------------- #
# Root settings
# --------------------------------------------------------------------------- #


class Settings(BaseSettings):
    """
    Root settings. Environment variables override YAML; YAML overrides defaults.
    """

    model_config = SettingsConfigDict(env_prefix="AETHER_", env_file=".env", extra="ignore")

    env: str = "development"
    mode: str = "paper"                  # paper | live | backtest
    config_path: str = "config/aether.yaml"
    initial_equity: float = 100_000.0

    markets: list[MarketEntry] = Field(default_factory=list)
    correlation_groups: dict[str, list[str]] = Field(default_factory=dict)

    risk: RiskConfig = Field(default_factory=RiskConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    portfolio: PortfolioConfig = Field(default_factory=PortfolioConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    bus: BusConfig = Field(default_factory=BusConfig)
    recovery: RecoveryConfig = Field(default_factory=RecoveryConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)

    # ------------------------------------------------------------------ #
    @classmethod
    def load(cls, config_path: str | None = None) -> Settings:
        path = Path(config_path or os.getenv("AETHER_CONFIG", "config/aether.yaml"))
        raw: dict[str, Any] = {}
        if path.exists():
            with path.open("r", encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
        return cls(**raw)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton accessor. Agents receive this via dependency injection."""
    return Settings.load()
