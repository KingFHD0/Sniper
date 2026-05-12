"""
AlphaEngine — the regime-aware strategy orchestrator.

Consumes `CandleEvent`s, classifies the regime, runs registered strategies,
and emits `SignalEvent`s for the AI scorer / Risk pipeline. Behavior adapts
by regime — there is no static trading logic.
"""

from __future__ import annotations

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import EventType, RegimeEvent, SignalEvent

from .base import Strategy
from .regime_classifier import MarketRegime, RegimeClassifier


class AlphaEngine(Agent):
    name = "alpha_engine"

    def __init__(self, bus: EventBus, strategies: list[Strategy]) -> None:
        super().__init__(bus)
        self.strategies = strategies
        self.classifier = RegimeClassifier()
        self.current_regime: MarketRegime = MarketRegime.RANGING

    async def run(self) -> None:
        async for ev in self.bus.stream(EventType.CANDLE):
            candle = ev.payload
            regime = self.classifier.classify(float(candle["close"]))
            if regime != self.current_regime:
                self.current_regime = regime
                await self.bus.publish(
                    RegimeEvent(source=self.name, payload={"regime": regime.value,
                                                           "symbol": candle["symbol"]})
                )

            aggressiveness = self._regime_aggressiveness(regime)
            for strat in self.strategies:
                signal = strat.on_candle(candle)
                if signal is None or signal.confidence * aggressiveness < 0.25:
                    continue
                await self.bus.publish(
                    SignalEvent(
                        source=strat.name,
                        payload={
                            "market": candle.get("market", "unknown"),
                            "symbol": signal.symbol,
                            "side": signal.side,
                            "confidence": signal.confidence * aggressiveness,
                            "strategy": signal.strategy,
                            "regime": regime.value,
                            "features": signal.features,
                        },
                    )
                )

    # ------------------------------------------------------------------ #
    @staticmethod
    def _regime_aggressiveness(regime: MarketRegime) -> float:
        return {
            MarketRegime.TRENDING_BULL: 1.10,
            MarketRegime.TRENDING_BEAR: 1.10,
            MarketRegime.RANGING: 0.70,
            MarketRegime.HIGH_VOL: 0.40,
            MarketRegime.LOW_LIQUIDITY: 0.30,
            MarketRegime.NEWS_UNSTABLE: 0.10,
        }.get(regime, 0.50)
