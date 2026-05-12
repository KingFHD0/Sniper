"""
RecoveryAgent — periodic snapshots + restore on boot.

Depends only on the public `snapshot()` / `restore()` contract of Agent, so
every subsystem participates in resilience by default.
"""

from __future__ import annotations

import asyncio

from aether.core.agent import Agent
from aether.core.bus import EventBus
from config.settings import RecoveryConfig

from .snapshots import SnapshotStore


class RecoveryAgent(Agent):
    name = "recovery"

    def __init__(self, bus: EventBus, cfg: RecoveryConfig, agents: list[Agent]) -> None:
        super().__init__(bus)
        self.cfg = cfg
        self.store = SnapshotStore(cfg.snapshot_dir)
        self.agents = agents

    async def on_boot_restore(self) -> None:
        for agent in self.agents:
            state = self.store.load(agent.name)
            if state:
                await agent.restore(state)
                self.log.info("recovery.restored", agent=agent.name)

    async def run(self) -> None:
        await self.on_boot_restore()
        while not self._stop.is_set():
            await asyncio.sleep(self.cfg.snapshot_interval_seconds)
            for agent in self.agents:
                try:
                    state = await agent.snapshot()
                    if state:
                        self.store.save(agent.name, state)
                except Exception as exc:  # noqa: BLE001
                    self.log.warning("recovery.snapshot_failed",
                                     agent=agent.name, error=str(exc))
