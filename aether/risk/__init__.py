"""Wealth-preservation risk engine."""

__all__ = ["CrossMarketRisk", "DrawdownGuard", "KellySizer", "KillSwitch", "RiskAgent"]


def __getattr__(name: str):
    if name == "KellySizer":
        from .kelly_sizer import KellySizer
        return KellySizer
    if name == "DrawdownGuard":
        from .drawdown_guard import DrawdownGuard
        return DrawdownGuard
    if name == "KillSwitch":
        from .kill_switch import KillSwitch
        return KillSwitch
    if name == "CrossMarketRisk":
        from .cross_market import CrossMarketRisk
        return CrossMarketRisk
    if name == "RiskAgent":
        from .agent import RiskAgent
        return RiskAgent
    raise AttributeError(name)
