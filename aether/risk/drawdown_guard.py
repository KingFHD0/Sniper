"""Drawdown throttle + daily-loss limiter. Both can veto new orders."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class DrawdownGuard:
    max_drawdown_pct: float
    max_daily_loss_pct: float
    equity_peak: float = 0.0
    equity: float = 0.0
    day_open_equity: float = 0.0

    def update_equity(self, equity: float, day_open: float | None = None) -> None:
        self.equity = equity
        self.equity_peak = max(self.equity_peak, equity)
        if day_open is not None:
            self.day_open_equity = day_open

    @property
    def current_drawdown(self) -> float:
        if self.equity_peak <= 0:
            return 0.0
        return max(0.0, (self.equity_peak - self.equity) / self.equity_peak)

    @property
    def daily_pnl_pct(self) -> float:
        if self.day_open_equity <= 0:
            return 0.0
        return (self.equity - self.day_open_equity) / self.day_open_equity

    def veto(self) -> str | None:
        if self.current_drawdown >= self.max_drawdown_pct:
            return "max_drawdown_exceeded"
        if -self.daily_pnl_pct >= self.max_daily_loss_pct:
            return "daily_loss_limit"
        return None
