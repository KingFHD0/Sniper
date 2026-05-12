"""
AIAgent — consumes raw `SignalEvent`s, enriches them with model-scored
confidence, and re-publishes as `SCORED_SIGNAL`. The Risk Agent subscribes
to the scored topic.

Loads a pickled scorer from `state/models/scorer.pkl` when present
(produced by `scripts/train_scorer.py`); falls back to `LinearSignalScorer`
otherwise. Models can be hot-swapped on disk between runs without touching
any other code.
"""

from __future__ import annotations

import asyncio

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import Event, EventType

from .feature_pipeline import FeaturePipeline
from .gbm_scorer import load_scorer
from .signal_scorer import LinearSignalScorer, SignalScorer


class AIAgent(Agent):
    name = "ai"

    def __init__(
        self,
        bus: EventBus,
        pipeline: FeaturePipeline | None = None,
        scorer: SignalScorer | None = None,
        model_path: str = "state/models/scorer.pkl",
    ) -> None:
        super().__init__(bus)
        self.pipeline = pipeline or FeaturePipeline()
        # Preference order: explicit scorer → loaded pickle → linear baseline
        self.scorer: SignalScorer = (
            scorer or load_scorer(model_path) or LinearSignalScorer()
        )
        self._latest_candle: dict | None = None
        self.log.info("ai.scorer_selected", name=getattr(self.scorer, "name", "?"))

    async def run(self) -> None:
        candle_sub = await self.bus.subscribe(EventType.CANDLE)
        signal_sub = await self.bus.subscribe(EventType.SIGNAL)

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
        # Model score in [-1, 1] — aligns with trade direction
        aligned = model_score if side == "buy" else -model_score
        # Blend: confidence is the prior; model shifts it smoothly
        adjusted = max(0.0, min(1.0, confidence * (1.0 + aligned * 0.6)))

        payload = dict(ev.payload)
        payload["confidence"] = adjusted
        payload["ai_score"] = model_score
        payload["price"] = float(candle.get("close", 0.0))
        payload["atr"] = float(candle.get("close", 0.0)) * 0.002
        payload.setdefault("market", ev.payload.get("market", "unknown"))

        await self.bus.publish(Event(type=EventType.SCORED_SIGNAL,
                                      source=self.name, payload=payload))
