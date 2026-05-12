"""
AIAgent — consumes raw `SignalEvent`s, enriches them with model-scored
confidence, and re-publishes as `SCORED_SIGNAL`. The Risk Agent subscribes
to the scored topic.

Loads a pickled scorer from `state/models/scorer.pkl` when present
(produced by `scripts/train_scorer.py` or `scripts/train_attention.py`);
falls back to `LinearSignalScorer` otherwise. Models can be hot-swapped on
disk between runs without touching any other code.

The AIAgent auto-detects sequence-based scorers (those exposing `seq_len`)
and feeds them a (T, F) matrix from the SequenceBuffer; simple vector
scorers receive the latest feature vector.
"""

from __future__ import annotations

import asyncio

from aether.core.agent import Agent
from aether.core.bus import EventBus
from aether.core.events import Event, EventType

from .feature_pipeline import FeaturePipeline
from .gbm_scorer import load_scorer
from .sequence import SequenceBuffer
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
        seq_len = getattr(self.scorer, "seq_len", 0)
        self._is_sequence = isinstance(seq_len, int) and seq_len > 0
        self._seq_buffer = SequenceBuffer(length=seq_len) if self._is_sequence else None
        self._latest_candle: dict | None = None
        self._latest_vector = None
        self.log.info("ai.scorer_selected",
                      name=getattr(self.scorer, "name", "?"),
                      sequence=self._is_sequence,
                      seq_len=seq_len if self._is_sequence else 0)

    async def run(self) -> None:
        candle_sub = await self.bus.subscribe(EventType.CANDLE)
        signal_sub = await self.bus.subscribe(EventType.SIGNAL)

        async def drain_candles() -> None:
            while True:
                ev = await candle_sub.queue.get()
                self._latest_candle = ev.payload
                vec = self.pipeline.update(ev.payload)
                self._latest_vector = vec
                if self._is_sequence and vec is not None:
                    self._seq_buffer.update(ev.payload.get("symbol", ""), vec)

        async def drain_signals() -> None:
            while True:
                ev = await signal_sub.queue.get()
                await self._score(ev)

        await asyncio.gather(drain_candles(), drain_signals())

    async def _score(self, ev: Event) -> None:
        candle = self._latest_candle or {}
        model_score = self._run_scorer(ev.payload.get("symbol", ""))
        confidence = float(ev.payload.get("confidence", 0.5))
        side = ev.payload.get("side", "flat")
        aligned = model_score if side == "buy" else -model_score
        adjusted = max(0.0, min(1.0, confidence * (1.0 + aligned * 0.6)))

        payload = dict(ev.payload)
        payload["confidence"] = adjusted
        payload["ai_score"] = model_score
        payload["price"] = float(candle.get("close", 0.0))
        payload["atr"] = float(candle.get("close", 0.0)) * 0.002
        payload.setdefault("market", ev.payload.get("market", "unknown"))

        await self.bus.publish(Event(type=EventType.SCORED_SIGNAL,
                                      source=self.name, payload=payload))

    # ------------------------------------------------------------------ #
    def _run_scorer(self, symbol: str) -> float:
        if self._is_sequence:
            import numpy as np
            buf = self._seq_buffer
            if buf is None or not buf.ready(symbol):
                return 0.0
            seq = buf.update(symbol, self._latest_vector) if False else None
            # We already pushed during drain_candles; fetch current window
            # via a fresh update of the last known vector would duplicate — instead:
            from collections import deque
            dq: deque = buf._by_symbol.get(symbol)  # noqa: SLF001
            if dq is None or len(dq) < buf.length:
                return 0.0
            mat = np.stack(list(dq), axis=0)
            return self.scorer.score(mat)
        if self._latest_vector is None:
            return 0.0
        return self.scorer.score(self._latest_vector)
