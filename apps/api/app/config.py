from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_host: str = "0.0.0.0"
    api_port: int = 8001
    api_secret_key: str = "change-me-in-production"
    cors_origins: str = "http://localhost:3001"
    youtube_api_key: str = ""

    database_url: str = "postgresql+asyncpg://lvf:lvf_dev_password@localhost:5433/label_video_factory"
    redis_url: str = "redis://localhost:6380/0"

    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin123"
    s3_bucket: str = "lvf-assets"
    s3_region: str = "us-east-1"
    asset_storage_backend: str = "local"
    asset_local_storage_path: str = "data/assets"
    asset_max_upload_bytes: int = 524_288_000

    render_output_path: str = "data/renders"
    render_watermark_enabled: bool = True
    render_watermark_text: str = "PREVIEW"
    render_watermark_fontfile: str = ""

    export_output_path: str = "data/exports"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
