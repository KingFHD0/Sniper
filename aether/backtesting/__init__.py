"""Backtesting lab."""

__all__ = ["PerformanceReport", "TickReplayEngine", "compute_report"]


def __getattr__(name: str):
    if name in ("PerformanceReport", "compute_report"):
        from .performance import PerformanceReport, compute_report
        return {"PerformanceReport": PerformanceReport, "compute_report": compute_report}[name]
    if name == "TickReplayEngine":
        from .replay_engine import TickReplayEngine
        return TickReplayEngine
    raise AttributeError(name)
