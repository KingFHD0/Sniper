"""Market data infrastructure."""

__all__ = ["CandleAggregator", "FeedManager", "MarketDataAgent", "Tick", "TickBuffer"]


def __getattr__(name: str):
    if name in ("Tick", "TickBuffer"):
        from .tick_buffer import Tick, TickBuffer
        return {"Tick": Tick, "TickBuffer": TickBuffer}[name]
    if name == "CandleAggregator":
        from .candle_aggregator import CandleAggregator
        return CandleAggregator
    if name == "FeedManager":
        from .feed_manager import FeedManager
        return FeedManager
    if name == "MarketDataAgent":
        from .agent import MarketDataAgent
        return MarketDataAgent
    raise AttributeError(name)
