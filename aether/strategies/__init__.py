"""Alpha engine — adaptive, regime-aware strategy layer."""

__all__ = [
    "AlphaEngine", "EnsembleStrategy",
    "MarketRegime", "MomentumStrategy", "OrderFlowStrategy",
    "RegimeClassifier", "Strategy", "StrategySignal", "VolumeProfileStrategy",
]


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
    if name == "MomentumStrategy":
        from .samples import MomentumStrategy
        return MomentumStrategy
    if name == "OrderFlowStrategy":
        from .order_flow import OrderFlowStrategy
        return OrderFlowStrategy
    if name == "VolumeProfileStrategy":
        from .volume_profile import VolumeProfileStrategy
        return VolumeProfileStrategy
    if name == "EnsembleStrategy":
        from .ensemble import EnsembleStrategy
        return EnsembleStrategy
    raise AttributeError(name)
