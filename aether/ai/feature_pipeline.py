"""
Feature pipeline.

Stateful, streaming feature computation. Accepts raw candles and yields a
numeric feature vector suitable for any scorer (linear, tree, transformer).
GPU acceleration is orthogonal — swap the implementation behind the same
interface.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np


@dataclass(slots=True)
class FeaturePipeline:
    window: int = 256
    _closes: deque[float] = field(default_factory=lambda: deque(maxlen=1024))
    _volumes: deque[float] = field(default_factory=lambda: deque(maxlen=1024))

    def update(self, candle: dict) -> np.ndarray | None:
        self._closes.append(float(candle["close"]))
        self._volumes.append(float(candle["volume"]))
        if len(self._closes) < 32:
            return None

        closes = np.asarray(self._closes, dtype=np.float64)
        volumes = np.asarray(self._volumes, dtype=np.float64)
        returns = np.diff(np.log(np.clip(closes, 1e-9, None)))

        return np.asarray(
            [
                returns[-1],
                returns[-5:].mean(),
                returns[-20:].mean(),
                returns[-20:].std(ddof=0),
                returns[-50:].std(ddof=0),
                (closes[-1] / closes[-20]) - 1.0,
                (closes[-1] / closes[-50]) - 1.0,
                volumes[-1] / (volumes[-20:].mean() + 1e-9),
            ],
            dtype=np.float64,
        )
