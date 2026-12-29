from pathlib import Path
from tempfile import SpooledTemporaryFile
from uuid import uuid4
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from .config import settings


CHUNK_SIZE = 1024 * 1024


class LocalFileStore:
    def __init__(self, root: str | None = None):
        self.root = Path(root or settings.storage_path)
        self.root.mkdir(parents=True, exist_ok=True)

    async def save(self, upload: UploadFile, max_size: int | None = None) -> tuple[str, int]:
        storage_key = uuid4().hex
        destination = self.root / storage_key
        size_bytes = 0
        try:
            with destination.open("wb") as output:
                while chunk := await upload.read(CHUNK_SIZE):
                    size_bytes += len(chunk)
                    if max_size is not None and size_bytes > max_size:
                        raise ValueError("file exceeds maximum size")
                    output.write(chunk)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        return storage_key, size_bytes

    def download_response(self, storage_key: str, content_type: str, filename: str):
        path = self.root / storage_key
        if not path.is_file():
            return None
        return FileResponse(path, media_type=content_type, filename=filename)

    def delete(self, storage_key: str) -> None:
        (self.root / storage_key).unlink(missing_ok=True)


class S3FileStore:
    def __init__(self, configuration=settings):
        self.client = boto3.client(
            "s3",
            endpoint_url=configuration.s3_endpoint_url,
            aws_access_key_id=configuration.s3_access_key,
            aws_secret_access_key=configuration.s3_secret_key,
            region_name="us-east-1",
            config=Config(s3={"addressing_style": "path"}),
        )
        self.bucket = configuration.s3_bucket
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError as error:
            error_code = error.response.get("Error", {}).get("Code")
            if error_code not in {"404", "NoSuchBucket", "NotFound"}:
                raise StorageConfigurationError(
                    f"S3 bucket check failed for '{self.bucket}' (error {error_code or 'unknown'})"
                ) from error
            try:
                self.client.create_bucket(Bucket=self.bucket)
            except (BotoCoreError, ClientError) as create_error:
                raise StorageConfigurationError(
                    f"S3 bucket '{self.bucket}' could not be created"
                ) from create_error
        except BotoCoreError as error:
            raise StorageConfigurationError("S3 storage is unreachable") from error

    async def save(self, upload: UploadFile, max_size: int | None = None) -> tuple[str, int]:
        storage_key = uuid4().hex
        size_bytes = 0
        with SpooledTemporaryFile(max_size=CHUNK_SIZE * 2) as temporary:
            while chunk := await upload.read(CHUNK_SIZE):
                size_bytes += len(chunk)
                if max_size is not None and size_bytes > max_size:
                    raise ValueError("file exceeds maximum size")
                temporary.write(chunk)
            temporary.seek(0)
            self.client.upload_fileobj(temporary, self.bucket, storage_key)
        return storage_key, size_bytes

    def download_response(self, storage_key: str, content_type: str, filename: str):
        try:
            body = self.client.get_object(Bucket=self.bucket, Key=storage_key)["Body"]
        except ClientError:
            return None

        def stream():
            try:
                while chunk := body.read(CHUNK_SIZE):
                    yield chunk
            finally:
                body.close()

        return StreamingResponse(
            stream(),
            media_type=content_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def delete(self, storage_key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=storage_key)


class StorageConfigurationError(RuntimeError):
    """Raised when configured object storage cannot be initialized safely."""


def build_file_store(configuration=settings):
    if configuration.storage_backend == "local":
        return LocalFileStore(configuration.storage_path)
    if configuration.storage_backend == "s3":
        return S3FileStore(configuration)
    raise StorageConfigurationError(
        f"Unsupported storage backend: {configuration.storage_backend}"
    )


@lru_cache(maxsize=1)
def get_file_store():
    """Initialize storage on first use, or during application startup."""

    return build_file_store()
