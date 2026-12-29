from pathlib import Path
from tempfile import SpooledTemporaryFile
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError
from botocore.config import Config
from fastapi import UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from .config import settings


CHUNK_SIZE = 1024 * 1024


class LocalFileStore:
    def __init__(self, root: str = settings.storage_path):
        self.root = Path(root)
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
    def __init__(self):
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name="us-east-1",
            config=Config(s3={"addressing_style": "path"}),
        )
        self.bucket = settings.s3_bucket
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.client.create_bucket(Bucket=self.bucket)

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


file_store = S3FileStore() if settings.storage_backend == "s3" else LocalFileStore()
