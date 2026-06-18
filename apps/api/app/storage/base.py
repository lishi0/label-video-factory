from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.config import settings
from app.storage.local import LocalStorageBackend


class StorageBackend(Protocol):
    async def save(self, key: str, data: bytes, content_type: str) -> str: ...

    async def delete(self, key: str) -> None: ...

    def resolve_local_path(self, key: str) -> Path: ...


def get_storage_backend() -> StorageBackend:
    if settings.asset_storage_backend.lower() == "s3":
        from app.storage.s3 import S3StorageBackend

        return S3StorageBackend()
    return LocalStorageBackend(Path(settings.asset_local_storage_path))
