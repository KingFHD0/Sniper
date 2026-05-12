"""
Encrypted credentials vault.

Credentials are read from environment variables at boot and held encrypted
in memory. The master key lives in `AETHER_VAULT_KEY` (never committed).
Drivers request credentials through this vault — they never touch `os.environ`
directly.
"""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass, field

from cryptography.fernet import Fernet, InvalidToken


@dataclass(slots=True)
class SecurityVault:
    master_key_env: str = "AETHER_VAULT_KEY"
    _fernet: Fernet | None = None
    _store: dict[str, bytes] = field(default_factory=dict)

    def __post_init__(self) -> None:
        raw = os.getenv(self.master_key_env)
        if not raw:
            # Ephemeral key — acceptable for paper/dev. Production must set the env.
            raw = base64.urlsafe_b64encode(os.urandom(32)).decode()
        self._fernet = Fernet(raw.encode() if isinstance(raw, str) else raw)

    def put(self, key: str, value: str) -> None:
        assert self._fernet
        self._store[key] = self._fernet.encrypt(value.encode())

    def get(self, key: str) -> str | None:
        assert self._fernet
        token = self._store.get(key)
        if token is None:
            return None
        try:
            return self._fernet.decrypt(token).decode()
        except InvalidToken:
            return None

    def load_from_env(self, keys: list[str]) -> None:
        for k in keys:
            v = os.getenv(k)
            if v:
                self.put(k, v)
