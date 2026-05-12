"""Market data infrastructure."""

__all__ = [
    "AlpacaBarIngestor", "Bar", "BinanceKlineIngestor",
    "CandleAggregator", "FeedManager", "HistoryStore",
    "MarketDataAgent", "Tick", "TickBuffer",
]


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
    if name in ("Bar", "HistoryStore"):
        from .history_store import Bar, HistoryStore
        return {"Bar": Bar, "HistoryStore": HistoryStore}[name]
    if name in ("AlpacaBarIngestor", "BinanceKlineIngestor"):
        from .ingest import AlpacaBarIngestor, BinanceKlineIngestor
        return {"AlpacaBarIngestor": AlpacaBarIngestor,
                "BinanceKlineIngestor": BinanceKlineIngestor}[name]
    raise AttributeError(name)
