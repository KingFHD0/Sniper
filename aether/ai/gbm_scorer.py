"""
Gradient Boosting scorer — tree-ensemble signal model.

Two implementations behind a single interface:
  1. `LightweightGBM`   — numpy-only, ~200 lines, good-enough for a baseline
                          and runnable anywhere (CI, sandbox, edge).
  2. `SklearnGBMScorer` — plug-in for scikit-learn / LightGBM when installed.

Both return a score in [-1, 1] for the signed direction/confidence. The
`SignalScorer` Protocol in `signal_scorer.py` accepts either.

Training data format (for the lightweight version):
    X: (n_samples, n_features)  float64
    y: (n_samples,)              float64 in [-1, 1] — realized forward
                                 direction * magnitude (or any label).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .signal_scorer import SignalScorer


# --------------------------------------------------------------------------- #
# Tiny decision-tree regressor (depth-limited, numpy-only).
# --------------------------------------------------------------------------- #
@dataclass
class _TreeNode:
    is_leaf: bool = True
    value: float = 0.0
    feature: int = 0
    threshold: float = 0.0
    left: "_TreeNode | None" = None
    right: "_TreeNode | None" = None


def _best_split(
    x: np.ndarray, y: np.ndarray, min_samples: int = 8
) -> tuple[int, float, float]:
    """Return (feature, threshold, MSE-after-split) for the best split."""
    n, d = x.shape
    best = (-1, 0.0, float("inf"))
    total_mean = float(y.mean())
    total_sse = float(((y - total_mean) ** 2).sum())
    for f in range(d):
        col = x[:, f]
        order = np.argsort(col, kind="stable")
        ys = y[order]
        cs = np.cumsum(ys)
        cs2 = np.cumsum(ys * ys)
        for i in range(min_samples, n - min_samples):
            left_sum = cs[i - 1]; right_sum = cs[-1] - left_sum
            left_sq = cs2[i - 1]; right_sq = cs2[-1] - left_sq
            l_n = i; r_n = n - i
            l_mse = left_sq - (left_sum * left_sum) / l_n
            r_mse = right_sq - (right_sum * right_sum) / r_n
            mse = l_mse + r_mse
            if mse < best[2] and mse < total_sse:
                best = (f, float(col[order[i - 1]]), float(mse))
    return best


def _build_tree(x: np.ndarray, y: np.ndarray, depth: int,
                max_depth: int, min_samples: int) -> _TreeNode:
    leaf = _TreeNode(is_leaf=True, value=float(y.mean()))
    if depth >= max_depth or x.shape[0] < 2 * min_samples:
        return leaf
    f, thr, mse = _best_split(x, y, min_samples=min_samples)
    if f < 0:
        return leaf
    mask = x[:, f] <= thr
    if mask.sum() < min_samples or (~mask).sum() < min_samples:
        return leaf
    node = _TreeNode(
        is_leaf=False, feature=f, threshold=thr,
        left=_build_tree(x[mask], y[mask], depth + 1, max_depth, min_samples),
        right=_build_tree(x[~mask], y[~mask], depth + 1, max_depth, min_samples),
    )
    return node


def _predict_tree(node: _TreeNode, x: np.ndarray) -> float:
    while not node.is_leaf:
        node = node.left if x[node.feature] <= node.threshold else node.right  # type: ignore[assignment]
    return node.value


# --------------------------------------------------------------------------- #
@dataclass
class LightweightGBM:
    """Minimal numpy-only gradient boosting regressor for signal scoring."""

    name: str = "gbm_lite"
    n_trees: int = 50
    max_depth: int = 3
    learning_rate: float = 0.08
    min_samples: int = 8
    _base: float = 0.0
    _trees: list[_TreeNode] = field(default_factory=list)
    _fitted: bool = False

    # ------------------------------------------------------------------ #
    def fit(self, x: np.ndarray, y: np.ndarray) -> "LightweightGBM":
        x = np.asarray(x, dtype=np.float64); y = np.asarray(y, dtype=np.float64)
        self._base = float(y.mean())
        residual = y - self._base
        trees: list[_TreeNode] = []
        for _ in range(self.n_trees):
            tree = _build_tree(x, residual, depth=0,
                               max_depth=self.max_depth,
                               min_samples=self.min_samples)
            preds = np.array([_predict_tree(tree, row) for row in x])
            residual = residual - self.learning_rate * preds
            trees.append(tree)
        self._trees = trees
        self._fitted = True
        return self

    # ------------------------------------------------------------------ #
    def score(self, features: np.ndarray) -> float:
        if not self._fitted or features is None:
            return 0.0
        x = np.asarray(features, dtype=np.float64)
        acc = self._base
        for t in self._trees:
            acc += self.learning_rate * _predict_tree(t, x)
        # Squash into [-1, 1]
        return float(math.tanh(acc))


# --------------------------------------------------------------------------- #
@dataclass
class SklearnGBMScorer:
    """Adapter around any scikit-learn regressor. Optional dependency."""

    name: str = "gbm_sklearn"
    model: Any = None

    @classmethod
    def from_default(cls) -> "SklearnGBMScorer":
        try:
            from sklearn.ensemble import GradientBoostingRegressor  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "SklearnGBMScorer requires scikit-learn: `pip install scikit-learn`"
            ) from exc
        return cls(model=GradientBoostingRegressor(
            n_estimators=100, max_depth=4, learning_rate=0.05,
        ))

    def fit(self, x: np.ndarray, y: np.ndarray) -> "SklearnGBMScorer":
        self.model.fit(np.asarray(x), np.asarray(y))
        return self

    def score(self, features: np.ndarray) -> float:
        if self.model is None or features is None:
            return 0.0
        raw = float(self.model.predict(np.asarray(features).reshape(1, -1))[0])
        return float(math.tanh(raw))


# --------------------------------------------------------------------------- #
def load_scorer(path: str | None) -> SignalScorer | None:
    """Load a pickled scorer (produced by training pipeline). Safe-fail."""
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    import pickle
    with p.open("rb") as fh:
        obj = pickle.load(fh)
    return obj if hasattr(obj, "score") else None
