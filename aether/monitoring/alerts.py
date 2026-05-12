"""
Alerting — Telegram + severity routing.

Agent-style sink that subscribes to key events on the EventBus and decides
which ones warrant a human-visible alert. Rate-limited per channel so a
misbehaving component cannot flood the operator.

Transports:
  * Telegram (HTTPS, no SDK — pure stdlib urllib)
  * `LoggerSink` fallback that just writes structured logs

Configure via env:
  TELEGRAM_BOT_TOKEN   — BotFather token
  TELEGRAM_CHAT_ID     — destination chat/channel id
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class Severity(str, Enum):
    INFO = "info"
    WARN = "warn"
    CRITICAL = "critical"


class AlertSink(Protocol):
    async def send(self, severity: Severity, title: str, body: str) -> None: ...


# --------------------------------------------------------------------------- #
@dataclass
class LoggerSink:
    """Fallback sink — always works, zero configuration."""

    name: str = "logger"

    async def send(self, severity: Severity, title: str, body: str) -> None:
        # Avoid requiring structlog at import time
        from aether.logs.logger import get_logger
        log = get_logger("alerts")
        emit = {
            Severity.INFO: log.info,
            Severity.WARN: log.warning,
            Severity.CRITICAL: log.error,
        }[severity]
        emit("alert", title=title, body=body)


# --------------------------------------------------------------------------- #
@dataclass
class TelegramSink:
    """
    Telegram alerts. Non-blocking — posts happen off the event loop.
    Fails silently (with a warning) if the network is down; alerts must
    never become a reason the trading loop stalls.
    """

    token: str
    chat_id: str
    name: str = "telegram"
    timeout_s: float = 4.0
    _base: str = field(init=False)

    def __post_init__(self) -> None:
        self._base = f"https://api.telegram.org/bot{self.token}/sendMessage"

    async def send(self, severity: Severity, title: str, body: str) -> None:
        text = self._format(severity, title, body)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._post, text)

    def _post(self, text: str) -> None:
        try:
            data = urllib.parse.urlencode({
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": "Markdown",
                "disable_web_page_preview": "true",
            }).encode("utf-8")
            req = urllib.request.Request(self._base, data=data, method="POST")
            urllib.request.urlopen(req, timeout=self.timeout_s).read()
        except Exception:  # noqa: BLE001 — alert failure must never crash trading
            from aether.logs.logger import get_logger
            get_logger("alerts").warning("telegram.send_failed")

    @staticmethod
    def _format(severity: Severity, title: str, body: str) -> str:
        icon = {Severity.INFO: "●", Severity.WARN: "▲",
                Severity.CRITICAL: "◆"}[severity]
        return f"{icon} *[{severity.value.upper()}]* _{title}_\n{body}"


# --------------------------------------------------------------------------- #
@dataclass
class AlertRouter:
    """
    Router with per-key rate limiting.

    Each alert has a dedupe `key`. At most `max_per_window` alerts for a
    given key are dispatched within `window_seconds`. Prevents a noisy
    component from paging the operator a thousand times during a storm.
    """

    sinks: list[AlertSink] = field(default_factory=list)
    window_seconds: float = 300.0
    max_per_window: int = 5
    _history: dict[str, deque[float]] = field(
        default_factory=lambda: defaultdict(deque))

    async def send(self, severity: Severity, key: str,
                   title: str, body: str) -> bool:
        """Return True if the alert was dispatched, False if rate-limited."""
        now = time.time()
        q = self._history[key]
        # Evict old entries
        while q and now - q[0] > self.window_seconds:
            q.popleft()
        if len(q) >= self.max_per_window:
            return False
        q.append(now)
        for sink in self.sinks:
            try:
                await sink.send(severity, title, body)
            except Exception:  # noqa: BLE001
                continue
        return True


# --------------------------------------------------------------------------- #
def build_default_router() -> AlertRouter:
    """Construct a router from env vars. Always has at least a LoggerSink."""
    sinks: list[AlertSink] = [LoggerSink()]
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if token and chat:
        sinks.append(TelegramSink(token=token, chat_id=chat))
    return AlertRouter(sinks=sinks)


__all__ = ["AlertRouter", "AlertSink", "LoggerSink", "Severity",
           "TelegramSink", "build_default_router"]
