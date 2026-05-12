"""Alpha engine — adaptive, regime-aware strategy layer."""

__all__ = ["AlphaEngine", "MarketRegime", "RegimeClassifier", "Strategy", "StrategySignal"]


def __getattr__(name: str):
    if name in ("Strategy", "StrategySignal"):
        from .base import Strategy, StrategySignal
        return {"Strategy": Strategy, "StrategySignal": StrategySignal}[name]
    if name in ("MarketRegime", "RegimeClassifier"):
        from .regime_classifier import MarketRegime, RegimeClassifier
        return {"MarketRegime": MarketRegime, "RegimeClassifier": RegimeClassifier}[name]
    if name == "AlphaEngine":
        from .alpha_engine import AlphaEngine
        return AlphaEngine
    raise AttributeError(name)
