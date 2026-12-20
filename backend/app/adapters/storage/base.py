"""Private object storage adapter interface."""

from typing import Protocol


class StorageBackend(Protocol):
    """Abstract private storage backend (local volume for MVP, S3/R2 for production)."""

    name: str

    def save(self, object_key: str, data: bytes, content_type: str) -> None:
        """Persist sanitized bytes under a randomized object_key."""

    def read(self, object_key: str) -> bytes:
        """Read stored bytes by object_key; raises FileNotFoundError if missing."""

    def delete(self, object_key: str) -> None:
        """Delete stored bytes if present."""

    def is_healthy(self) -> bool:
        """Return True if storage backend is writable/reachable."""
