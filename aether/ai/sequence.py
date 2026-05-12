"""
Sequence features — keeps the last N feature vectors for context-aware models.

The FeaturePipeline emits one 24-dim vector per candle. Many real alphas
(momentum exhaustion, volatility regime shifts, order flow accumulation)
live across a *sequence* of candles, not a single one. This buffer is the
handoff point between per-candle features and sequence models.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np


@dataclass
class SequenceBuffer:
    """Rolling window of feature vectors, per symbol."""

    length: int = 64
    _by_symbol: dict = field(default_factory=dict)

    def update(self, symbol: str, vector) -> "np.ndarray | None":
        """
        Push a new feature vector into the symbol's window. Returns the
        full (length, n_features) matrix once warmed up, else None.
        """
        import numpy as np
        buf = self._by_symbol.setdefault(symbol, deque(maxlen=self.length))
        buf.append(np.asarray(vector, dtype=np.float64))
        if len(buf) < self.length:
            return None
        return np.stack(list(buf), axis=0)

    def ready(self, symbol: str) -> bool:
        buf = self._by_symbol.get(symbol)
        return buf is not None and len(buf) >= self.length


__all__ = ["SequenceBuffer"]
