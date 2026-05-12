# The Hyperbrain — Sequence-Aware Scorer

The brain has a new layer: a **sequence-aware scorer** that looks at the
last N feature vectors, not just the latest one. This unlocks signals
that live across time (momentum exhaustion, volatility regime shifts,
order flow accumulation).

## Two implementations

| Scorer                    | Dependencies | When to use                          |
|---------------------------|--------------|--------------------------------------|
| `AttentionScorer`         | numpy only   | Default. Trains in seconds on CPU.   |
| `TorchTransformerScorer`  | PyTorch opt. | When you want the full DL stack.     |

Both expose the same `score(sequence_matrix) -> float in [-1, 1]` contract.

## How the AIAgent picks the right input

The agent auto-detects a sequence scorer by checking for a `seq_len`
attribute. If present, it feeds a `(T, F)` matrix from the
`SequenceBuffer`; otherwise it feeds the latest feature vector.

You can swap between model types by simply replacing
`state/models/scorer.pkl` — no code changes.

## Training the hyperbrain

```bash
# 1) Ingest at least a few thousand bars per symbol
make ingest

# 2) Train the attention scorer on that history
make train-attention
# → fits AttentionScorer (numpy) on overlapping 64-bar windows
# → saves to state/models/scorer.pkl

# 3) Launch — AIAgent loads the new model on boot
make multi
```

If there is no history yet, `train_attention` falls back to paper-simulator
data so you can sanity-check the pipeline before ingesting real bars.

## Architecture of `AttentionScorer`

Single-head self-attention + linear head, entirely in numpy:

```
Q = X @ Wq ;  K = X @ Wk ;  V = X @ Wv
scores  = softmax(Q @ K^T / sqrt(F))
context = (scores @ V)[-1]         # last-step attended representation
y       = tanh(context @ Wo + b)
```

Training uses vanilla gradient descent with MSE loss. At the default
64×24 shape and a few thousand samples, a full fit runs in a few seconds
on a laptop CPU.

## Upgrading to PyTorch

```bash
pip install torch
```

Then in `scripts/train_attention.py`, replace:

```python
scorer = AttentionScorer(...)
```

with:

```python
from aether.ai.attention_scorer import TorchTransformerScorer
scorer = TorchTransformerScorer(...).build()
# ... your preferred torch training loop ...
```

Save the same way (`save_scorer(scorer, "state/models/scorer.pkl")`) —
the AIAgent loads it identically.
