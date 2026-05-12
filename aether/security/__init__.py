"""Security architecture."""

__all__ = ["AuditLog", "SecurityVault"]


def __getattr__(name: str):
    if name == "AuditLog":
        from .audit import AuditLog
        return AuditLog
    if name == "SecurityVault":
        from .vault import SecurityVault
        return SecurityVault
    raise AttributeError(name)
