"""Core primitives: event bus, events, Agent base, Orchestrator."""

__all__ = [
    "Agent",
    "CandleEvent",
    "Event",
    "EventBus",
    "EventType",
    "FillEvent",
    "Orchestrator",
    "OrderEvent",
    "RegimeEvent",
    "RejectEvent",
    "SignalEvent",
    "Subscription",
    "SystemEvent",
    "TickEvent",
]


def __getattr__(name: str):
    if name == "EventBus" or name == "Subscription":
        from .bus import EventBus, Subscription
        return {"EventBus": EventBus, "Subscription": Subscription}[name]
    if name in {
        "CandleEvent", "Event", "EventType", "FillEvent", "OrderEvent",
        "RegimeEvent", "RejectEvent", "SignalEvent", "SystemEvent", "TickEvent",
    }:
        from . import events as _events
        return getattr(_events, name)
    if name == "Agent":
        from .agent import Agent
        return Agent
    if name == "Orchestrator":
        from .orchestrator import Orchestrator
        return Orchestrator
    raise AttributeError(name)
