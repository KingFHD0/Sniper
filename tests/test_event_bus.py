"""Event bus smoke test — the heart of the system must beat."""

from __future__ import annotations

import asyncio

import pytest

from aether.core.bus import EventBus
from aether.core.events import Event, EventType


@pytest.mark.asyncio
async def test_pubsub_roundtrip() -> None:
    bus = EventBus(queue_size=10)
    sub = await bus.subscribe(EventType.TICK)

    await bus.publish(Event(type=EventType.TICK, source="test", payload={"x": 1}))
    ev = await asyncio.wait_for(sub.queue.get(), timeout=1.0)

    assert ev.type is EventType.TICK
    assert ev.payload == {"x": 1}

    await bus.close()


@pytest.mark.asyncio
async def test_multiple_subscribers_fanout() -> None:
    bus = EventBus(queue_size=10)
    a = await bus.subscribe(EventType.SIGNAL)
    b = await bus.subscribe(EventType.SIGNAL)

    await bus.publish(Event(type=EventType.SIGNAL, source="test", payload={}))

    assert (await asyncio.wait_for(a.queue.get(), 1.0)).type is EventType.SIGNAL
    assert (await asyncio.wait_for(b.queue.get(), 1.0)).type is EventType.SIGNAL
    await bus.close()
