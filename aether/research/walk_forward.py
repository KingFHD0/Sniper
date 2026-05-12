"""
Walk-forward optimization.

Iterates rolling in-sample / out-of-sample windows to evaluate parameter
stability — the single most important sanity check against overfitting.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(slots=True)
class WalkForwardResult:
    window_starts: list[int]
    in_sample_scores: list[float]
    out_sample_scores: list[float]


class WalkForward:
    def __init__(self, train_size: int, test_size: int, step: int) -> None:
        self.train_size = train_size
        self.test_size = test_size
        self.step = step

    def run(
        self,
        data: list,
        evaluator: Callable[[Iterable, Iterable], tuple[float, float]],
    ) -> WalkForwardResult:
        starts: list[int] = []
        insample: list[float] = []
        outsample: list[float] = []
        i = 0
        while i + self.train_size + self.test_size <= len(data):
            train = data[i : i + self.train_size]
            test = data[i + self.train_size : i + self.train_size + self.test_size]
            s_in, s_out = evaluator(train, test)
            starts.append(i)
            insample.append(s_in)
            outsample.append(s_out)
            i += self.step
        return WalkForwardResult(starts, insample, outsample)
