"""Portfolio intelligence."""

__all__ = ["CorrelationEngine", "ExposureTracker", "PortfolioAgent",
           "TradeLedger", "TradeRecord"]


def __getattr__(name: str):
    if name == "ExposureTracker":
        from .exposure import ExposureTracker
        return ExposureTracker
    if name == "CorrelationEngine":
        from .correlation import CorrelationEngine
        return CorrelationEngine
    if name == "PortfolioAgent":
        from .agent import PortfolioAgent
        return PortfolioAgent
    if name in ("TradeLedger", "TradeRecord"):
        from .ledger import TradeLedger, TradeRecord
        return {"TradeLedger": TradeLedger, "TradeRecord": TradeRecord}[name]
    raise AttributeError(name)
