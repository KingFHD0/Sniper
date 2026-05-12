"""
Kelly-fraction position sizer with a hard cap.

The raw Kelly fraction is rarely optimal in practice — institutional books
cap it (typically 0.25x) to absorb model error. We also floor it at the
configured per-trade risk to keep sizing adaptive but bounded.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class KellySizer:
    risk_per_trade_pct: float
    cap: float = 0.25

    def fraction(self, win_prob: float, win_loss_ratio: float) -> float:
        """Return the fraction of equity to risk on this opportunity."""
        if win_loss_ratio <= 0 or not 0 < win_prob < 1:
            return self.risk_per_trade_pct
        kelly = win_prob - (1 - win_prob) / win_loss_ratio
        kelly = max(0.0, min(kelly, self.cap))
        return max(self.risk_per_trade_pct, kelly * self.risk_per_trade_pct / 0.01)

    def quantity(self, equity: float, price: float, stop_distance: float,
                 win_prob: float, win_loss_ratio: float) -> float:
        """Translate the Kelly fraction into a concrete quantity (size-agnostic)."""
        if stop_distance <= 0 or price <= 0:
            return 0.0
        dollar_risk = equity * self.fraction(win_prob, win_loss_ratio)
        return dollar_risk / stop_distance
