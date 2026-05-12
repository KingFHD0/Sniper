"""
Signal scorer.

An abstract interface over model families. The default is a bounded linear
scorer used as a baseline; transformer / RL / gradient-boosted models plug
in behind the same protocol.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class SignalScorer(Protocol):
    name: str
    def score(self, features: np.ndarray) -> float: ...


class LinearSignalScorer:
    name = "linear"

    def __init__(self, weights: np.ndarray | None = None) -> None:
        self.weights = weights if weights is not None else np.array(
            [1.0, 1.5, 0.75, -1.0, -0.5, 0.8, 0.4, 0.3]
        )

    def score(self, features: np.ndarray) -> float:
        if features.shape[0] != self.weights.shape[0]:
            return 0.0
        raw = float(np.tanh(features @ self.weights))
        return max(-1.0, min(1.0, raw))
