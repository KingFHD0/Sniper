"""Market definitions — the contract shared by every driver.

The rest of the system uses these types and never touches vendor SDKs
directly. Swap Binance for Bybit for MT5 for Alpaca without touching
strategy, risk, or execution code.
"""

__all__ = ["Market", "MarketRegistry", "MarketKind"]


def __getattr__(name: str):
    if name in ("Market", "MarketKind"):
        from .market import Market, MarketKind
        return {"Market": Market, "MarketKind": MarketKind}[name]
    if name == "MarketRegistry":
        from .registry import MarketRegistry
        return MarketRegistry
    raise AttributeError(name)
