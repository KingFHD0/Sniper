"""
Attention-based sequence scorer — the hyperbrain.

Implements a small *self-attention* block over a sequence of feature
vectors, entirely in numpy. This is the modern "pay attention to the parts
of the past that matter right now" architecture, scaled down so it:

  * trains in seconds on CPU
  * runs O(seq_len * dim) per score — still hot-path friendly
  * requires zero external libraries beyond numpy

An optional `TorchTransformerScorer` adapter is provided for users who
want the full deep-learning stack; it loads only if `torch` is installed.

Training:
    scorer = AttentionScorer(seq_len=64, n_features=24).fit(sequences, labels)
    scorer.score(sequence_matrix)   # in [-1, 1]
"""

from __future__ import annotations

import math
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .signal_scorer import SignalScorer


# --------------------------------------------------------------------------- #
def _softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    shifted = x - np.max(x, axis=axis, keepdims=True)
    exp = np.exp(shifted)
    return exp / np.sum(exp, axis=axis, keepdims=True)


# --------------------------------------------------------------------------- #
@dataclass
class AttentionScorer:
    """
    Scaled single-head self-attention + linear head, numpy only.

    Forward pass over a (T, F) sequence:
        Q = X @ Wq ;  K = X @ Wk ;  V = X @ Wv
        scores = softmax(Q @ K.T / sqrt(F))
        context = (scores @ V)[-1]         # attended last-step representation
        y = tanh(context @ Wo + bo)

    Training: vanilla gradient descent with mean-squared error. Stable for
    the small scale we target (64×24 sequences, a few thousand samples).
    """

    name: str = "attention"
    seq_len: int = 64
    n_features: int = 24
    hidden: int = 24
    lr: float = 0.01
    n_epochs: int = 80
    seed: int = 7

    # Parameters (initialized in fit/from_state)
    Wq: np.ndarray = field(default_factory=lambda: np.empty(0))
    Wk: np.ndarray = field(default_factory=lambda: np.empty(0))
    Wv: np.ndarray = field(default_factory=lambda: np.empty(0))
    Wo: np.ndarray = field(default_factory=lambda: np.empty(0))
    bo: float = 0.0
    _fitted: bool = False

    # ------------------------------------------------------------------ #
    def _init_params(self) -> None:
        rng = np.random.default_rng(self.seed)
        scale = 1.0 / math.sqrt(self.n_features)
        self.Wq = rng.normal(0, scale, size=(self.n_features, self.hidden))
        self.Wk = rng.normal(0, scale, size=(self.n_features, self.hidden))
        self.Wv = rng.normal(0, scale, size=(self.n_features, self.hidden))
        self.Wo = rng.normal(0, scale, size=(self.hidden,))
        self.bo = 0.0

    # ------------------------------------------------------------------ #
    def _forward(self, x: np.ndarray) -> tuple[float, dict]:
        """Single forward pass over one (T, F) sequence."""
        Q = x @ self.Wq
        K = x @ self.Wk
        V = x @ self.Wv
        scale = math.sqrt(self.hidden)
        scores = _softmax((Q @ K.T) / scale, axis=-1)
        context = (scores @ V)[-1]                  # last-step context
        pre = float(context @ self.Wo + self.bo)
        y = math.tanh(pre)
        return y, {"Q": Q, "K": K, "V": V, "scores": scores,
                   "context": context, "pre": pre, "x": x}

    # ------------------------------------------------------------------ #
    def fit(self, sequences: np.ndarray, labels: np.ndarray) -> "AttentionScorer":
        """
        sequences: (n, T, F) float64
        labels:    (n,)      in [-1, 1]
        """
        X = np.asarray(sequences, dtype=np.float64)
        y = np.asarray(labels, dtype=np.float64)
        if X.ndim != 3 or X.shape[1] != self.seq_len or X.shape[2] != self.n_features:
            raise ValueError(
                f"expected shape (n,{self.seq_len},{self.n_features}), got {X.shape}")
        if self.Wq.size == 0:
            self._init_params()

        n = X.shape[0]
        for _ in range(self.n_epochs):
            # Mini-batch gradient descent (whole-batch — small enough)
            dWq = np.zeros_like(self.Wq)
            dWk = np.zeros_like(self.Wk)
            dWv = np.zeros_like(self.Wv)
            dWo = np.zeros_like(self.Wo)
            dbo = 0.0

            for i in range(n):
                y_hat, cache = self._forward(X[i])
                err = y_hat - y[i]                   # dL/dy
                dpre = err * (1.0 - y_hat * y_hat)   # tanh'
                # dL/dWo
                dWo += dpre * cache["context"]
                dbo += dpre
                # dL/dcontext
                dcontext = dpre * self.Wo            # (hidden,)
                scores = cache["scores"]
                V = cache["V"]
                # context = last row of scores @ V
                # Only the last-row attention weights contribute to gradient here.
                # dV = outer(scores[-1], dcontext)
                dV = np.outer(scores[-1], dcontext)  # (T, hidden)
                # dscores_last = dcontext @ V.T
                dscores_last = V @ dcontext          # (T,)
                # Softmax jacobian at last row
                s_last = scores[-1]
                dlogits_last = s_last * (dscores_last - np.dot(s_last, dscores_last))
                # Build full dlogits (other rows get zero contribution here)
                dlogits = np.zeros_like(scores)
                dlogits[-1] = dlogits_last

                Q = cache["Q"]; K = cache["K"]
                scale = math.sqrt(self.hidden)
                dQ = (dlogits / scale) @ K
                dK = (dlogits.T / scale) @ Q
                dx = X[i]
                dWq += dx.T @ dQ
                dWk += dx.T @ dK
                dWv += dx.T @ dV

            # Gradient step (average over batch)
            self.Wq -= self.lr * dWq / n
            self.Wk -= self.lr * dWk / n
            self.Wv -= self.lr * dWv / n
            self.Wo -= self.lr * dWo / n
            self.bo -= self.lr * dbo / n

        self._fitted = True
        return self

    # ------------------------------------------------------------------ #
    def score(self, features: np.ndarray) -> float:
        """
        `features` must be a (T, F) matrix (a single sequence). If a flat
        vector is passed for backwards compatibility, returns 0 safely.
        """
        if features is None:
            return 0.0
        x = np.asarray(features, dtype=np.float64)
        if x.ndim != 2 or x.shape != (self.seq_len, self.n_features):
            return 0.0
        if not self._fitted:
            return 0.0
        y, _ = self._forward(x)
        return float(max(-1.0, min(1.0, y)))


# --------------------------------------------------------------------------- #
@dataclass
class TorchTransformerScorer:
    """
    Optional — full PyTorch Transformer encoder. Activated only if torch is
    installed. Same `score(sequence)` contract as AttentionScorer.
    """

    name: str = "torch_transformer"
    seq_len: int = 64
    n_features: int = 24
    d_model: int = 48
    n_heads: int = 4
    n_layers: int = 2
    _model: object = None

    def build(self) -> "TorchTransformerScorer":
        try:
            import torch
            import torch.nn as nn
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("TorchTransformerScorer requires PyTorch") from exc

        class _Net(nn.Module):
            def __init__(self, n_features: int, d_model: int,
                         n_heads: int, n_layers: int) -> None:
                super().__init__()
                self.proj = nn.Linear(n_features, d_model)
                enc = nn.TransformerEncoderLayer(
                    d_model=d_model, nhead=n_heads, dim_feedforward=d_model*2,
                    batch_first=True, dropout=0.1,
                )
                self.encoder = nn.TransformerEncoder(enc, num_layers=n_layers)
                self.head = nn.Linear(d_model, 1)

            def forward(self, x):          # (B, T, F)
                h = self.proj(x)
                h = self.encoder(h)
                return torch.tanh(self.head(h[:, -1, :])).squeeze(-1)

        self._model = _Net(self.n_features, self.d_model,
                           self.n_heads, self.n_layers).eval()
        return self

    def score(self, features) -> float:      # pragma: no cover - optional
        import torch
        if self._model is None:
            return 0.0
        x = torch.from_numpy(np.asarray(features, dtype=np.float32)).unsqueeze(0)
        with torch.no_grad():
            y = self._model(x)
        return float(y.item())


# --------------------------------------------------------------------------- #
def save_scorer(scorer, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        pickle.dump(scorer, fh)


__all__ = ["AttentionScorer", "TorchTransformerScorer", "save_scorer"]
