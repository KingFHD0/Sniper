"""
AIAgent — consumes raw `SignalEvent`s, enriches them with model-scored
confidence, and re-publishes as `SCORED_SIGNAL`. The Risk Agent subscribes
to the scored topic.
"""

from __future__ import annotations

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import Event, EventType

from .feature_pipeline import FeaturePipeline
from .signal_scorer import LinearSignalScorer, SignalScorer


class AIAgent(Agent):
    name = "ai"

    def __init__(
        self,
        bus: EventBus,
        pipeline: FeaturePipeline | None = None,
        scorer: SignalScorer | None = None,
    ) -> None:
        super().__init__(bus)
        self.pipeline = pipeline or FeaturePipeline()
        self.scorer = scorer or LinearSignalScorer()
        self._latest_candle: dict | None = None

    async def run(self) -> None:
        candle_sub = await self.bus.subscribe(EventType.CANDLE)
        signal_sub = await self.bus.subscribe(EventType.SIGNAL)

        import asyncio

        async def drain_candles() -> None:
            while True:
                ev = await candle_sub.queue.get()
                self._latest_candle = ev.payload
                self.pipeline.update(ev.payload)

        async def drain_signals() -> None:
            while True:
                ev = await signal_sub.queue.get()
                await self._score(ev)

        await asyncio.gather(drain_candles(), drain_signals())

    async def _score(self, ev: Event) -> None:
        candle = self._latest_candle or {}
        features = self.pipeline.update(candle) if candle else None
        model_score = self.scorer.score(features) if features is not None else 0.0
        confidence = float(ev.payload.get("confidence", 0.5))
        side = ev.payload.get("side", "flat")
        boost = model_score if side == "buy" else -model_score
        adjusted = max(0.0, min(1.0, confidence * (1.0 + boost * 0.5)))

        payload = dict(ev.payload)
        payload["confidence"] = adjusted
        payload["ai_score"] = model_score
        payload["price"] = float(candle.get("close", 0.0))
        payload["atr"] = float(candle.get("close", 0.0)) * 0.002
        payload.setdefault("market", ev.payload.get("market", "unknown"))

        await self.bus.publish(Event(type=EventType.SCORED_SIGNAL, source=self.name, payload=payload))
