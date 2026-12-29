from fastapi.testclient import TestClient

from app.main import app


def test_register_login_me_and_logout():
    with TestClient(app) as client:
        registration = client.post(
            "/auth/register",
            json={"email": "alice@example.com", "password": "correct horse battery"},
        )
        assert registration.status_code == 201
        assert registration.json()["email"] == "alice@example.com"
        assert "password" not in registration.json()

        login = client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "correct horse battery"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        assert len(token) > 20

        authenticated = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert authenticated.status_code == 200
        assert authenticated.json()["email"] == "alice@example.com"

        logout = client.post(
            "/auth/logout", headers={"Authorization": f"Bearer {token}"}
        )
        assert logout.status_code == 204
        assert client.get(
            "/auth/me", headers={"Authorization": f"Bearer {token}"}
        ).status_code == 401


def test_invalid_credentials_are_rejected():
    with TestClient(app) as client:
        client.post(
            "/auth/register",
            json={"email": "bob@example.com", "password": "correct horse battery"},
        )
        response = client.post(
            "/auth/login",
            json={"email": "bob@example.com", "password": "wrong password"},
        )
        assert response.status_code == 401


def test_registration_validates_password_and_normalizes_email():
    with TestClient(app) as client:
        too_short = client.post(
            "/auth/register",
            json={"email": "short@example.com", "password": "too short"},
        )
        assert too_short.status_code == 422

        registration = client.post(
            "/auth/register",
            json={"email": "Alice2@Example.com", "password": "correct horse battery"},
        )
        assert registration.status_code == 201
        assert registration.json()["email"] == "alice2@example.com"

        duplicate = client.post(
            "/auth/register",
            json={"email": "ALICE2@example.com", "password": "correct horse battery"},
        )
        assert duplicate.status_code == 409
