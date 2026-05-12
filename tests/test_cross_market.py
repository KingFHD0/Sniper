"""Cross-market risk enforcement."""

from __future__ import annotations

from aether.risk.cross_market import CrossMarketRisk


def test_per_market_budget_caps_exposure() -> None:
    r = CrossMarketRisk(global_gross_cap=10.0)
    r.set_budgets(equity=100_000, allocations={
        "binance_spot": 0.30,
        "mt5_fx_metals": 0.30,
    })
    # 10k is under the 30k cap → approved
    assert r.veto("binance_spot", notional=10_000, equity=100_000) is None
    r.on_fill("binance_spot", 25_000)
    # Another 10k would push us to 35k on a 30k cap → vetoed
    assert r.veto("binance_spot", 10_000, equity=100_000) == "market_budget_exceeded:binance_spot"


def test_correlation_group_cap() -> None:
    r = CrossMarketRisk(
        global_gross_cap=10.0,
        correlation_groups={"crypto": ["binance_spot", "bybit_linear"]},
        group_cap_pct=0.40,
    )
    r.set_budgets(equity=100_000, allocations={
        "binance_spot": 0.50, "bybit_linear": 0.50,
    })
    r.on_fill("binance_spot", 30_000)
    # 30k + 15k = 45k > 40% group cap on 100k equity → vetoed
    assert r.veto("bybit_linear", 15_000, equity=100_000) == "correlation_group_cap:crypto"


def test_global_gross_cap() -> None:
    r = CrossMarketRisk(global_gross_cap=1.0)  # 100% equity total
    r.set_budgets(equity=100_000, allocations={
        "binance_spot": 0.90, "alpaca_stocks": 0.90,
    })
    r.on_fill("binance_spot", 80_000)
    assert r.veto("alpaca_stocks", 25_000, equity=100_000) == "global_gross_exposure_exceeded"


def test_unknown_market_vetoed() -> None:
    r = CrossMarketRisk()
    r.set_budgets(equity=100_000, allocations={"binance_spot": 0.5})
    assert r.veto("ghost_venue", 1000, equity=100_000) == "unknown_market_ghost_venue"
