import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "SECUREDROP_DATABASE_URL", "sqlite+pysqlite:///./securedrop.db"
    )
    session_ttl_seconds: int = int(
        os.getenv("SECUREDROP_SESSION_TTL_SECONDS", "3600")
    )
    storage_path: str = os.getenv("SECUREDROP_STORAGE_PATH", "./storage")
    storage_backend: str = os.getenv("SECUREDROP_STORAGE_BACKEND", "local")
    s3_endpoint_url: str = os.getenv("SECUREDROP_S3_ENDPOINT_URL", "http://127.0.0.1:9000")
    s3_bucket: str = os.getenv("SECUREDROP_S3_BUCKET", "securedrop")
    s3_access_key: str = os.getenv("SECUREDROP_S3_ACCESS_KEY", "minioadmin")
    s3_secret_key: str = os.getenv("SECUREDROP_S3_SECRET_KEY", "minioadmin")
    auto_create_tables: bool = os.getenv("SECUREDROP_AUTO_CREATE_TABLES", "true").lower() == "true"
    rate_limit_backend: str = os.getenv("SECUREDROP_RATE_LIMIT_BACKEND", "memory")
    redis_url: str = os.getenv("SECUREDROP_REDIS_URL", "redis://127.0.0.1:6379/0")
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "SECUREDROP_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    )


settings = Settings()
