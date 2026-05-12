"""AI layer — model-agnostic, future-proof."""

__all__ = [
    "AIAgent", "AttentionScorer", "FeaturePipeline", "LinearSignalScorer",
    "LightweightGBM", "SequenceBuffer", "SignalScorer",
    "SklearnGBMScorer", "TorchTransformerScorer", "load_scorer", "save_scorer",
]


def __getattr__(name: str):
    if name in ("SignalScorer", "LinearSignalScorer"):
        from .signal_scorer import LinearSignalScorer, SignalScorer
        return {"SignalScorer": SignalScorer, "LinearSignalScorer": LinearSignalScorer}[name]
    if name == "FeaturePipeline":
        from .feature_pipeline import FeaturePipeline
        return FeaturePipeline
    if name == "AIAgent":
        from .agent import AIAgent
        return AIAgent
    if name in ("LightweightGBM", "SklearnGBMScorer", "load_scorer"):
        from . import gbm_scorer as _g
        return getattr(_g, name)
    if name in ("AttentionScorer", "TorchTransformerScorer", "save_scorer"):
        from . import attention_scorer as _a
        return getattr(_a, name)
    if name == "SequenceBuffer":
        from .sequence import SequenceBuffer
        return SequenceBuffer
    raise AttributeError(name)
