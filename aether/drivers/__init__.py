"""Broker / exchange adapters."""

# Keep this __init__ minimal to avoid circular imports with
# aether.data and aether.execution at package-init time.

__all__ = ["ExecutionDriver", "HistoricalDriver", "MarketDataDriver", "SimulatedDriver"]


def __getattr__(name: str):  # lazy imports (PEP 562)
    if name in ("ExecutionDriver", "MarketDataDriver"):
        from .base import ExecutionDriver, MarketDataDriver
        return {"ExecutionDriver": ExecutionDriver,
                "MarketDataDriver": MarketDataDriver}[name]
    if name == "SimulatedDriver":
        from .simulated import SimulatedDriver
        return SimulatedDriver
    if name == "HistoricalDriver":
        from .historical import HistoricalDriver
        return HistoricalDriver
    raise AttributeError(name)
