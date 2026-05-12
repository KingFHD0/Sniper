"""
Cross-Market Risk Manager.

Sits alongside the RiskAgent and enforces budgets at the portfolio level:
  - per-market dollar budget (from config.markets[*].capital_pct)
  - global gross exposure cap
  - correlated-group cap (e.g. BTC + ETH share the 'crypto_major' group)

Signals that pass single-trade risk still go through here before becoming
OrderEvents. This is what lets you trade 4 venues simultaneously without
accidentally concentrating 90% of capital in crypto during a meme pump.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(slots=True)
class MarketBudget:
    market: str
    capital_cap: float        # max dollar exposure this market may hold
    deployed: float = 0.0     # current dollar exposure


@dataclass(slots=True)
class CrossMarketRisk:
    budgets: dict[str, MarketBudget] = field(default_factory=dict)
    global_gross_cap: float = 1.5        # fraction of equity across all markets
    correlation_groups: dict[str, list[str]] = field(default_factory=dict)
    group_cap_pct: float = 0.6           # any correlated group can hold ≤ 60% gross

    # ------------------------------------------------------------------ #
    def set_budgets(self, equity: float, allocations: dict[str, float]) -> None:
        """Rebuild budgets from latest equity and config allocations."""
        self.budgets = {
            m: MarketBudget(market=m, capital_cap=equity * pct,
                            deployed=self.budgets.get(m, MarketBudget(m, 0.0)).deployed)
            for m, pct in allocations.items()
        }

    def on_fill(self, market: str, notional: float) -> None:
        if market in self.budgets:
            self.budgets[market].deployed += notional

    # ------------------------------------------------------------------ #
    def veto(self, market: str, notional: float, equity: float) -> str | None:
        """Return a veto reason, or None to approve the order."""
        b = self.budgets.get(market)
        if b is None:
            return f"unknown_market_{market}"
        if b.deployed + notional > b.capital_cap:
            return f"market_budget_exceeded:{market}"

        total_gross = sum(x.deployed for x in self.budgets.values()) + notional
        if total_gross > equity * self.global_gross_cap:
            return "global_gross_exposure_exceeded"

        # Correlated-group cap
        for group, members in self.correlation_groups.items():
            if market not in members:
                continue
            group_exp = sum(self.budgets[m].deployed for m in members
                            if m in self.budgets) + notional
            if group_exp > equity * self.group_cap_pct:
                return f"correlation_group_cap:{group}"
        return None

    # ------------------------------------------------------------------ #
    def report(self, equity: float) -> dict:
        out: dict = {"equity": equity, "markets": {}}
        for name, b in self.budgets.items():
            out["markets"][name] = {
                "cap": b.capital_cap,
                "deployed": b.deployed,
                "utilization": (b.deployed / b.capital_cap) if b.capital_cap else 0.0,
            }
        out["total_gross"] = sum(b.deployed for b in self.budgets.values())
        return out
