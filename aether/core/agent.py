"""
Agent base class.

Every concern in AETHER-OMNI is encapsulated in an `Agent`. Agents are
asynchronous, independently supervised, and communicate only through the
`EventBus`. They expose lifecycle hooks (`start`, `stop`) and resilience
hooks (`snapshot`, `restore`).
"""

from __future__ import annotations

import abc
import asyncio
from typing import Any

from aether.logs.logger import get_logger

from .bus import EventBus


class Agent(abc.ABC):
    """Abstract supervised agent."""

    name: str = "agent"

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.log = get_logger(self.name)
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop.clear()
        self.log.info("agent.start")
        self._task = asyncio.create_task(self._run_guarded(), name=f"agent:{self.name}")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        self.log.info("agent.stop")

    async def _run_guarded(self) -> None:
        try:
            await self.run()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            self.log.exception("agent.crash", error=str(exc))
            raise

    # ------------------------------------------------------------------ #
    # Subclass contract
    # ------------------------------------------------------------------ #
    @abc.abstractmethod
    async def run(self) -> None:
        """Main async loop. Subscribe to bus topics and publish events here."""

    # ------------------------------------------------------------------ #
    # Resilience contract — Recovery agent persists/restores these.
    # ------------------------------------------------------------------ #
    async def snapshot(self) -> dict[str, Any]:
        """Return a serializable state snapshot. Override when stateful."""
        return {}

    async def restore(self, state: dict[str, Any]) -> None:
        """Restore from a previously persisted snapshot. Override when stateful."""
        return None
