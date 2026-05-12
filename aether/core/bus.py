"""
Asynchronous event bus.

Topic-based pub/sub with bounded queues, backpressure awareness, and a
pluggable transport interface. The default backend is an in-process asyncio
bus; `RedisStreamsBus` and `NatsBus` can be added behind the same interface
without touching any agent.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from .events import Event, EventType


Handler = Callable[[Event], Awaitable[None]]


@dataclass(slots=True)
class Subscription:
    """Token returned from `subscribe`; used to unsubscribe cleanly."""

    topic: EventType
    queue: asyncio.Queue[Event]


class BusBackend(Protocol):
    """Transport-agnostic backend. Implement to swap in Redis Streams, NATS, etc."""

    async def publish(self, event: Event) -> None: ...
    async def stream(self, topic: EventType) -> AsyncIterator[Event]: ...
    async def close(self) -> None: ...


class EventBus:
    """
    In-process asyncio event bus — the default transport.

    Characteristics:
      * bounded per-subscriber queues (backpressure-safe)
      * non-blocking publish with overflow telemetry
      * topic wildcards via EventType enum
      * deterministic shutdown
    """

    def __init__(self, queue_size: int = 10_000) -> None:
        self._queue_size = queue_size
        self._subs: dict[EventType, list[asyncio.Queue[Event]]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._closed = False
        self.dropped_events = 0

    # ------------------------------------------------------------------ #
    async def publish(self, event: Event) -> None:
        """Fan-out publish. Never raises on full subscribers — records drop."""
        if self._closed:
            return
        for q in list(self._subs.get(event.type, ())):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                self.dropped_events += 1

    # ------------------------------------------------------------------ #
    async def subscribe(self, topic: EventType) -> Subscription:
        async with self._lock:
            q: asyncio.Queue[Event] = asyncio.Queue(maxsize=self._queue_size)
            self._subs[topic].append(q)
            return Subscription(topic=topic, queue=q)

    async def unsubscribe(self, sub: Subscription) -> None:
        async with self._lock:
            if sub.queue in self._subs.get(sub.topic, []):
                self._subs[sub.topic].remove(sub.queue)

    # ------------------------------------------------------------------ #
    async def stream(self, topic: EventType) -> AsyncIterator[Event]:
        """Async iterator over a topic — idiomatic for agents."""
        sub = await self.subscribe(topic)
        try:
            while not self._closed:
                yield await sub.queue.get()
        finally:
            await self.unsubscribe(sub)

    # ------------------------------------------------------------------ #
    async def close(self) -> None:
        self._closed = True
        async with self._lock:
            self._subs.clear()
