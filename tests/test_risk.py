"""Risk primitives — sizing, drawdown, kill switch."""

from __future__ import annotations

from aether.risk.drawdown_guard import DrawdownGuard
from aether.risk.kelly_sizer import KellySizer
from aether.risk.kill_switch import KillSwitch


def test_kelly_sizer_dynamic() -> None:
    sizer = KellySizer(risk_per_trade_pct=0.005, cap=0.25)
    qty = sizer.quantity(equity=100_000, price=100.0, stop_distance=2.0,
                          win_prob=0.55, win_loss_ratio=1.8)
    assert qty > 0
    # Doubling equity must (at least) proportionally scale size.
    qty2 = sizer.quantity(equity=200_000, price=100.0, stop_distance=2.0,
                           win_prob=0.55, win_loss_ratio=1.8)
    assert qty2 >= qty


def test_drawdown_guard_vetoes() -> None:
    g = DrawdownGuard(max_drawdown_pct=0.1, max_daily_loss_pct=0.05)
    g.update_equity(100_000, day_open=100_000)
    assert g.veto() is None
    g.update_equity(88_000, day_open=100_000)
    assert g.veto() == "max_drawdown_exceeded"


def test_kill_switch_trips_on_black_swan() -> None:
    ks = KillSwitch(threshold_drawdown_pct=0.25)
    assert not ks.check(0.10)
    assert ks.check(0.30)
    assert ks.tripped
