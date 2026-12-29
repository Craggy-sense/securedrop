from fastapi.testclient import TestClient

from app.main import app


def authenticated_client() -> tuple[TestClient, dict[str, str]]:
    client = TestClient(app)
    client.__enter__()
    client.post(
        "/auth/register",
        json={"email": "files@example.com", "password": "correct horse battery"},
    )
    login = client.post(
        "/auth/login",
        json={"email": "files@example.com", "password": "correct horse battery"},
    )
    return client, {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_file_lifecycle_enforces_authentication_and_ownership():
    client, headers = authenticated_client()
    try:
        upload = client.post(
            "/files",
            headers=headers,
            files={"upload": ("notes.txt", b"private note", "text/plain")},
        )
        assert upload.status_code == 201
        file_id = upload.json()["id"]
        assert upload.json()["size_bytes"] == 12

        listing = client.get("/files", headers=headers)
        assert listing.status_code == 200
        assert [item["id"] for item in listing.json()] == [file_id]

        download = client.get(f"/files/{file_id}/download", headers=headers)
        assert download.status_code == 200
        assert download.content == b"private note"

        delete = client.delete(f"/files/{file_id}", headers=headers)
        assert delete.status_code == 204
        assert client.get(f"/files/{file_id}/download", headers=headers).status_code == 404
    finally:
        client.__exit__(None, None, None)


def test_private_file_routes_require_authentication():
    with TestClient(app) as client:
        assert client.get("/files").status_code == 401
        assert client.post(
            "/files", files={"upload": ("notes.txt", b"private", "text/plain")}
        ).status_code == 401


def test_upload_rejects_unsupported_types_and_sanitizes_filename():
    client, headers = authenticated_client()
    try:
        rejected = client.post(
            "/files",
            headers=headers,
            files={"upload": ("script.html", b"<script>alert(1)</script>", "text/html")},
        )
        assert rejected.status_code == 415

        accepted = client.post(
            "/files",
            headers=headers,
            files={"upload": ("../../report.txt", b"safe content", "text/plain")},
        )
        assert accepted.status_code == 201
        assert accepted.json()["original_name"] == "report.txt"
    finally:
        client.__exit__(None, None, None)


def test_upload_rejects_mismatched_file_signature():
    client, headers = authenticated_client()
    try:
        response = client.post(
            "/files",
            headers=headers,
            files={"upload": ("report.pdf", b"this is not a PDF", "application/pdf")},
        )
        assert response.status_code == 415
        assert response.json()["detail"] == "File signature does not match its content type"
    finally:
        client.__exit__(None, None, None)
