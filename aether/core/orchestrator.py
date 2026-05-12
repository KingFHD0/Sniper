"""
Orchestrator — the strategy-agnostic supervisor.

Responsibilities:
  * boot agents in a deterministic order
  * supervise them with exponential-backoff restart
  * broadcast heartbeats
  * dispatch periodic snapshots to the RecoveryAgent
  * coordinate graceful shutdown

The orchestrator itself holds no strategy logic. It is the nervous system.
"""

from __future__ import annotations

import asyncio
import signal
from dataclasses import dataclass, field

from aether.logs.logger import get_logger

from .agent import Agent
from .bus import EventBus
from .events import EventType, SystemEvent


@dataclass(slots=True)
class _Supervised:
    agent: Agent
    restarts: int = 0
    backoff: float = 0.5
    task: asyncio.Task[None] | None = None


@dataclass(slots=True)
class Orchestrator:
    bus: EventBus
    agents: list[Agent] = field(default_factory=list)
    heartbeat_seconds: float = 1.0
    _supervised: list[_Supervised] = field(default_factory=list)
    _stopping: asyncio.Event = field(default_factory=asyncio.Event)

    def __post_init__(self) -> None:
        self.log = get_logger("orchestrator")

    # ------------------------------------------------------------------ #
    def register(self, agent: Agent) -> None:
        self._supervised.append(_Supervised(agent=agent))
        self.agents.append(agent)

    # ------------------------------------------------------------------ #
    async def start(self) -> None:
        self.log.info("orchestrator.start", agents=[a.name for a in self.agents])
        for s in self._supervised:
            s.task = asyncio.create_task(self._supervise(s), name=f"supervisor:{s.agent.name}")
        asyncio.create_task(self._heartbeat_loop(), name="heartbeat")

    async def stop(self) -> None:
        self._stopping.set()
        self.log.info("orchestrator.stop")
        for s in self._supervised:
            await s.agent.stop()
            if s.task:
                s.task.cancel()
        await self.bus.close()

    async def run_forever(self) -> None:
        """Block until SIGINT/SIGTERM, then shut down cleanly."""
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self._stopping.set)
            except NotImplementedError:
                # Windows / restricted environments
                pass
        await self.start()
        await self._stopping.wait()
        await self.stop()

    # ------------------------------------------------------------------ #
    async def _supervise(self, s: _Supervised) -> None:
        """Exponential-backoff restart — self-healing agent execution."""
        while not self._stopping.is_set():
            try:
                await s.agent.start()
                assert s.agent._task is not None  # noqa: SLF001
                await s.agent._task                # noqa: SLF001
                if self._stopping.is_set():
                    return
                raise RuntimeError(f"agent {s.agent.name} exited unexpectedly")
            except asyncio.CancelledError:
                return
            except Exception as exc:  # noqa: BLE001
                s.restarts += 1
                self.log.warning(
                    "agent.restart",
                    agent=s.agent.name,
                    attempt=s.restarts,
                    backoff=s.backoff,
                    error=str(exc),
                )
                await asyncio.sleep(s.backoff)
                s.backoff = min(s.backoff * 2, 30.0)

    async def _heartbeat_loop(self) -> None:
        while not self._stopping.is_set():
            await self.bus.publish(
                SystemEvent(
                    type=EventType.HEARTBEAT,
                    source="orchestrator",
                    payload={"agents": [a.name for a in self.agents]},
                )
            )
            await asyncio.sleep(self.heartbeat_seconds)
