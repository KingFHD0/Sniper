"""Institutional performance report: Sharpe, Sortino, max drawdown, profit factor."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(slots=True)
class PerformanceReport:
    total_return: float
    sharpe: float
    sortino: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    trades: int


def compute_report(equity_curve: list[float], trades: list[float]) -> PerformanceReport:
    if len(equity_curve) < 2:
        return PerformanceReport(0, 0, 0, 0, 0, 0, 0)

    eq = np.asarray(equity_curve, dtype=np.float64)
    returns = np.diff(np.log(np.clip(eq, 1e-9, None)))
    downside = returns[returns < 0]

    total_return = eq[-1] / eq[0] - 1.0
    sharpe = (returns.mean() / (returns.std(ddof=0) + 1e-9)) * math.sqrt(252 * 24 * 60)
    sortino = (returns.mean() / (downside.std(ddof=0) + 1e-9)) * math.sqrt(252 * 24 * 60) if downside.size else 0.0

    peak = np.maximum.accumulate(eq)
    max_dd = float(((peak - eq) / peak).max())

    wins = [t for t in trades if t > 0]
    losses = [t for t in trades if t < 0]
    win_rate = len(wins) / len(trades) if trades else 0.0
    profit_factor = (sum(wins) / abs(sum(losses))) if losses else float("inf") if wins else 0.0

    return PerformanceReport(
        total_return=float(total_return),
        sharpe=float(sharpe),
        sortino=float(sortino),
        max_drawdown=max_dd,
        win_rate=float(win_rate),
        profit_factor=float(profit_factor),
        trades=len(trades),
    )
