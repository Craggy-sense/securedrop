from fastapi.testclient import TestClient

from app.main import app


def setup_owner(client: TestClient) -> tuple[dict[str, str], int]:
    client.post(
        "/auth/register",
        json={"email": "shares@example.com", "password": "correct horse battery"},
    )
    login = client.post(
        "/auth/login",
        json={"email": "shares@example.com", "password": "correct horse battery"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    upload = client.post(
        "/files",
        headers=headers,
        files={"upload": ("report.txt", b"share me", "text/plain")},
    )
    return headers, upload.json()["id"]


def test_password_protected_share_expires_by_download_limit():
    with TestClient(app) as client:
        headers, file_id = setup_owner(client)
        created = client.post(
            "/shares",
            headers=headers,
            json={
                "file_id": file_id,
                "expires_in_seconds": 3600,
                "password": "share password 123",
                "max_downloads": 1,
            },
        )
        assert created.status_code == 201
        share = created.json()
        token = share["token"]

        assert client.get(f"/shares/{token}/download").status_code == 401
        assert client.get(
            f"/shares/{token}/download", headers={"X-Share-Password": "wrong password"}
        ).status_code == 401

        download = client.get(
            f"/shares/{token}/download", headers={"X-Share-Password": "share password 123"}
        )
        assert download.status_code == 200
        assert download.content == b"share me"
        assert client.get(
            f"/shares/{token}/download", headers={"X-Share-Password": "share password 123"}
        ).status_code == 410


def test_revoked_share_cannot_be_downloaded():
    with TestClient(app) as client:
        headers, file_id = setup_owner(client)
        created = client.post(
            "/shares", headers=headers, json={"file_id": file_id, "expires_in_seconds": 3600}
        )
        token = created.json()["token"]
        assert client.delete(f"/shares/{created.json()['id']}", headers=headers).status_code == 204
        assert client.get(f"/shares/{token}/download").status_code == 410


def test_share_creation_enforces_owner_and_expiry_bounds():
    with TestClient(app) as client:
        headers, file_id = setup_owner(client)

        too_short = client.post(
            "/shares",
            headers=headers,
            json={"file_id": file_id, "expires_in_seconds": 30},
        )
        assert too_short.status_code == 422

        missing_file = client.post(
            "/shares",
            headers=headers,
            json={"file_id": 99999, "expires_in_seconds": 3600},
        )
        assert missing_file.status_code == 404
