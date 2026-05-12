"""Telemetry, health, latency observability."""

__all__ = ["MonitoringAgent", "TelemetryStore"]


def __getattr__(name: str):
    if name == "TelemetryStore":
        from .telemetry import TelemetryStore
        return TelemetryStore
    if name == "MonitoringAgent":
        from .agent import MonitoringAgent
        return MonitoringAgent
    raise AttributeError(name)
