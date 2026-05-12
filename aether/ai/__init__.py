"""AI layer — model-agnostic, future-proof."""

__all__ = [
    "AIAgent", "FeaturePipeline", "LinearSignalScorer", "LightweightGBM",
    "SignalScorer", "SklearnGBMScorer", "load_scorer",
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
    raise AttributeError(name)
