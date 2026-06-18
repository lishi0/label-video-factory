from __future__ import annotations

import tempfile
from pathlib import Path

import boto3
from botocore.client import Config

from app.config import settings


class S3StorageBackend:
    def __init__(self) -> None:
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4"),
        )
        self.bucket = settings.s3_bucket
        self._cache_dir = Path(tempfile.gettempdir()) / "lvf-asset-cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    async def save(self, key: str, data: bytes, content_type: str) -> str:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return key

    async def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)
        cached = self._cache_dir / key.replace("/", "_")
        if cached.exists():
            cached.unlink()

    def resolve_local_path(self, key: str) -> Path:
        cached = self._cache_dir / key.replace("/", "_")
        if not cached.exists():
            self.client.download_file(self.bucket, key, str(cached))
        return cached
