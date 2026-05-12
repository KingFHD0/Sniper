"""
Strategy Ensemble.

Combines multiple strategies (Momentum, Order Flow, Volume Profile...) and
emits a single unified signal per symbol. Weights adapt over time based on
each strategy's recent realized win-rate — when Order Flow is hot, it
dominates; when markets are choppy, Volume Profile gets the vote.

This is the actual "brain" — the Alpha Engine now asks *this*.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

from .base import Strategy, StrategySignal


@dataclass
class _StratStats:
    name: str
    wins: int = 0
    losses: int = 0
    recent: deque[int] = field(default_factory=lambda: deque(maxlen=50))

    def record(self, pnl_sign: int) -> None:
        self.recent.append(pnl_sign)
        if pnl_sign > 0: self.wins += 1
        elif pnl_sign < 0: self.losses += 1

    @property
    def win_rate(self) -> float:
        if not self.recent:
            return 0.5
        wins = sum(1 for x in self.recent if x > 0)
        return wins / len(self.recent)


@dataclass
class EnsembleStrategy:
    """Weighted ensemble of strategies with adaptive reallocation."""

    name: str = "ensemble"
    strategies: list[Strategy] = field(default_factory=list)
    min_votes_agree: int = 1                 # how many must agree to emit
    base_weight: float = 1.0
    _stats: dict[str, _StratStats] = field(default_factory=dict)
    _last_signal: dict[str, StrategySignal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for s in self.strategies:
            self._stats[s.name] = _StratStats(name=s.name)

    # ------------------------------------------------------------------ #
    def on_candle(self, candle: dict) -> StrategySignal | None:
        votes: dict[str, tuple[float, list[str], dict]] = defaultdict(
            lambda: (0.0, [], {})
        )
        for strat in self.strategies:
            sig = strat.on_candle(candle)
            if sig is None or sig.side not in ("buy", "sell"):
                continue
            w = self.base_weight * (0.5 + self._stats[strat.name].win_rate)
            signed = w * sig.confidence * (1 if sig.side == "buy" else -1)
            s, names, feats = votes[sig.symbol]
            votes[sig.symbol] = (s + signed, names + [strat.name],
                                 {**feats, **{f"{strat.name}_conf": sig.confidence}})
            self._last_signal[strat.name] = sig

        if candle["symbol"] not in votes:
            return None
        total, names, feats = votes[candle["symbol"]]
        if len(names) < self.min_votes_agree or abs(total) < 0.15:
            return None

        side = "buy" if total > 0 else "sell"
        norm = min(0.97, abs(total) / max(len(self.strategies), 1))
        return StrategySignal(
            symbol=candle["symbol"], side=side, confidence=norm,
            strategy=self.name,
            features={**feats, "voters": float(len(names)),
                      "ensemble_score": total},
        )

    # ------------------------------------------------------------------ #
    def record_outcome(self, strategy: str, pnl: float) -> None:
        """Called by Portfolio / Monitoring when a trade closes."""
        if strategy in self._stats:
            self._stats[strategy].record(1 if pnl > 0 else -1 if pnl < 0 else 0)

    def weights(self) -> dict[str, float]:
        return {n: 0.5 + s.win_rate for n, s in self._stats.items()}
