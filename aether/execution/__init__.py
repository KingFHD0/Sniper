"""Execution engine."""

__all__ = ["ExecutionAgent", "LatencyMonitor", "Order", "OrderResult", "SmartRouter"]


def __getattr__(name: str):  # lazy imports — break any dep cycles
    if name in ("Order", "OrderResult"):
        from .orders import Order, OrderResult
        return {"Order": Order, "OrderResult": OrderResult}[name]
    if name == "LatencyMonitor":
        from .latency_monitor import LatencyMonitor
        return LatencyMonitor
    if name == "SmartRouter":
        from .smart_router import SmartRouter
        return SmartRouter
    if name == "ExecutionAgent":
        from .agent import ExecutionAgent
        return ExecutionAgent
    raise AttributeError(name)
