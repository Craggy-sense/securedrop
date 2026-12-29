import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from app.main import app


pytestmark = pytest.mark.skipif(
    os.environ.get("SECUREDROP_DATABASE_URL", "").startswith("sqlite"),
    reason="requires PostgreSQL row-lock behavior",
)


def test_postgres_download_limit_allows_only_one_concurrent_download():
    with TestClient(app) as client:
        client.post(
            "/auth/register",
            json={"email": "concurrency@example.com", "password": "correct horse battery"},
        )
        login = client.post(
            "/auth/login",
            json={"email": "concurrency@example.com", "password": "correct horse battery"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        upload = client.post(
            "/files",
            headers=headers,
            files={"upload": ("report.txt", b"concurrency", "text/plain")},
        )
        file_id = upload.json()["id"]
        share = client.post(
            "/shares",
            headers=headers,
            json={"file_id": file_id, "expires_in_seconds": 3600, "max_downloads": 1},
        ).json()

    barrier = Barrier(2)

    def download_once():
        with TestClient(app) as client:
            barrier.wait()
            return client.get(f"/shares/{share['token']}/download").status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _index: download_once(), range(2)))

    assert sorted(statuses) == [200, 410]
