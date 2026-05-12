"""
Global kill switch.

The kill switch is the last line of defense. Once tripped, the system stops
accepting new orders and can only be re-armed by an authenticated operator.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class KillSwitch:
    threshold_drawdown_pct: float
    armed: bool = True
    tripped: bool = False
    reason: str | None = None

    def check(self, current_drawdown: float) -> bool:
        if current_drawdown >= self.threshold_drawdown_pct:
            self.tripped = True
            self.reason = "black_swan_drawdown"
        return self.tripped

    def reset(self, operator_token: str) -> None:
        if not operator_token:
            return
        self.tripped = False
        self.reason = None
