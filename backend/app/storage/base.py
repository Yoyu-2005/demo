from abc import ABC, abstractmethod


class StorageBackend(ABC):
    """Opaque blob storage. Local disk today, S3 later."""

    @abstractmethod
    def save(self, data: bytes, extension: str) -> str:
        """Store the bytes under a new random key and return it."""

    @abstractmethod
    def load(self, key: str) -> bytes: ...
