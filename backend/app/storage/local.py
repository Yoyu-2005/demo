import re
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.storage.base import StorageBackend

_KEY = re.compile(r"^[0-9a-f]{32}\.[a-z]{3,4}$")


class LocalStorage(StorageBackend):
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        if not _KEY.match(key):  # never let a key escape the upload directory
            raise ValueError("Invalid storage key")
        return self.root / key

    def save(self, data: bytes, extension: str) -> str:
        key = f"{uuid.uuid4().hex}.{extension}"
        self.root.mkdir(parents=True, exist_ok=True)
        self._path(key).write_bytes(data)
        return key

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()


def get_storage() -> StorageBackend:
    return LocalStorage(get_settings().upload_dir)
