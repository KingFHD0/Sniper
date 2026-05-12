"""
Typed event contracts.

Every message flowing through the `EventBus` is a subclass of `Event`. Agents
depend only on these contracts — never on one another's internals. This is
what keeps the system horizontally scalable and independently replaceable.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


class EventType(str, Enum):
    # Market data
    TICK = "market.tick"
    CANDLE = "market.candle"
    REGIME = "market.regime"
    # Strategy / AI
    SIGNAL = "strategy.signal"
    SCORED_SIGNAL = "ai.scored_signal"
    # Execution
    ORDER = "execution.order"
    FILL = "execution.fill"
    REJECT = "execution.reject"
    # Risk / portfolio
    RISK_VETO = "risk.veto"
    ALLOCATION = "portfolio.allocation"
    # System
    SYSTEM = "system"
    HEARTBEAT = "system.heartbeat"
    SNAPSHOT = "system.snapshot"


Side = Literal["buy", "sell"]
OrderType = Literal["market", "limit", "stop", "twap", "vwap"]


@dataclass(slots=True, frozen=True)
class Event:
    """Base immutable event."""

    type: EventType
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: float = field(default_factory=time.time)
    source: str = "system"
    payload: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Typed helpers — returned/consumed by specific agents for ergonomics.
# --------------------------------------------------------------------------- #


@dataclass(slots=True, frozen=True)
class TickEvent(Event):
    type: EventType = EventType.TICK


@dataclass(slots=True, frozen=True)
class CandleEvent(Event):
    type: EventType = EventType.CANDLE


@dataclass(slots=True, frozen=True)
class RegimeEvent(Event):
    type: EventType = EventType.REGIME


@dataclass(slots=True, frozen=True)
class SignalEvent(Event):
    type: EventType = EventType.SIGNAL


@dataclass(slots=True, frozen=True)
class OrderEvent(Event):
    type: EventType = EventType.ORDER


@dataclass(slots=True, frozen=True)
class FillEvent(Event):
    type: EventType = EventType.FILL


@dataclass(slots=True, frozen=True)
class RejectEvent(Event):
    type: EventType = EventType.REJECT


@dataclass(slots=True, frozen=True)
class SystemEvent(Event):
    type: EventType = EventType.SYSTEM
