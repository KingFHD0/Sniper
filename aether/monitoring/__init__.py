"""Telemetry, health, latency observability."""

__all__ = [
    "AlertRouter", "LoggerSink", "MetricRegistry", "MonitoringAgent",
    "ObservabilityAgent", "PrometheusExporter", "Severity", "TelegramSink",
    "TelemetryStore", "build_default_router",
]


def __getattr__(name: str):
    if name == "TelemetryStore":
        from .telemetry import TelemetryStore
        return TelemetryStore
    if name == "MonitoringAgent":
        from .agent import MonitoringAgent
        return MonitoringAgent
    if name in ("AlertRouter", "LoggerSink", "Severity",
                "TelegramSink", "build_default_router"):
        from . import alerts as _a
        return getattr(_a, name)
    if name in ("MetricRegistry", "PrometheusExporter"):
        from . import prometheus as _p
        return getattr(_p, name)
    if name == "ObservabilityAgent":
        from .observability import ObservabilityAgent
        return ObservabilityAgent
    raise AttributeError(name)
