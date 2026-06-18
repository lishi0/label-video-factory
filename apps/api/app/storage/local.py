from __future__ import annotations

from pathlib import Path


class LocalStorageBackend:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    async def save(self, key: str, data: bytes, content_type: str) -> str:
        path = self.resolve_local_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    async def delete(self, key: str) -> None:
        path = self.resolve_local_path(key)
        if path.exists():
            path.unlink()

    def resolve_local_path(self, key: str) -> Path:
        return self.root / key
