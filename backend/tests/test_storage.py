import asyncio
from io import BytesIO
from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError
from moto import mock_aws
from starlette.datastructures import Headers, UploadFile

from app.storage import (
    LocalFileStore,
    S3FileStore,
    StorageConfigurationError,
    build_file_store,
)


def storage_settings(**overrides):
    values = {
        "storage_backend": "local",
        "storage_path": "/tmp/securedrop-test-storage",
        "s3_endpoint_url": "http://127.0.0.1:9000",
        "s3_bucket": "securedrop",
        "s3_access_key": "test-access",
        "s3_secret_key": "test-secret",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_local_backend_is_built_without_network_access(tmp_path):
    store = build_file_store(storage_settings(storage_path=str(tmp_path)))

    assert isinstance(store, LocalFileStore)
    assert store.root == tmp_path


def test_unknown_backend_fails_with_actionable_error():
    with pytest.raises(StorageConfigurationError, match="Unsupported storage backend"):
        build_file_store(storage_settings(storage_backend="unknown"))


def test_s3_creates_missing_bucket(monkeypatch):
    class FakeClient:
        def __init__(self):
            self.created = False

        def head_bucket(self, **_kwargs):
            raise ClientError({"Error": {"Code": "404"}}, "HeadBucket")

        def create_bucket(self, **_kwargs):
            self.created = True

    client = FakeClient()
    monkeypatch.setattr("app.storage.boto3.client", lambda *_args, **_kwargs: client)

    S3FileStore(storage_settings(storage_backend="s3"))

    assert client.created is True


def test_s3_permission_failure_is_not_masked_as_missing_bucket(monkeypatch):
    class FakeClient:
        created = False

        def head_bucket(self, **_kwargs):
            raise ClientError({"Error": {"Code": "403"}}, "HeadBucket")

        def create_bucket(self, **_kwargs):
            self.created = True

    client = FakeClient()
    monkeypatch.setattr("app.storage.boto3.client", lambda *_args, **_kwargs: client)

    with pytest.raises(StorageConfigurationError, match="S3 bucket check failed"):
        S3FileStore(storage_settings(storage_backend="s3"))

    assert client.created is False


@mock_aws
def test_s3_store_round_trip_upload_download_and_delete():
    store = S3FileStore(storage_settings(storage_backend="s3", s3_endpoint_url=None))
    upload = UploadFile(
        file=BytesIO(b"S3 integration content"),
        filename="report.txt",
        headers=Headers({"content-type": "text/plain"}),
    )

    key, size = asyncio.run(store.save(upload, max_size=1024))
    assert size == len(b"S3 integration content")

    response = store.download_response(key, "text/plain", "report.txt")

    async def read_response():
        return b"".join([chunk async for chunk in response.body_iterator])

    assert asyncio.run(read_response()) == b"S3 integration content"
    store.delete(key)
    assert store.download_response(key, "text/plain", "report.txt") is None
