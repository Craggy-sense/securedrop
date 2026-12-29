# SecureDrop

SecureDrop is a security-first file-sharing platform for controlled uploads and downloads.

## Milestone 1

This milestone establishes the local development shape:

- FastAPI backend with a health endpoint
- React + TypeScript frontend
- Separate application layers for future authentication, authorization, storage, and audit logging
- No credentials or cloud configuration committed to the repository

## Run the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000` and the health endpoint is
`http://127.0.0.1:8000/health`.

## Run the frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend runs at `http://127.0.0.1:5173`.

## Current API surface

- `GET /health` - process readiness check
- `POST /auth/register` - create an account with an Argon2-hashed password
- `POST /auth/login` - issue an opaque bearer session token
- `POST /auth/logout` - revoke the current session
- `GET /auth/me` - return the authenticated user
- `POST /files` - upload an owned file
- `GET /files` - list the current user's files
- `GET /files/{id}/download` - download an owned file
- `DELETE /files/{id}` - delete an owned file
- `POST /shares` - create a controlled share link
- `GET /shares` - list the current user's share links
- `DELETE /shares/{id}` - revoke an owned share link
- `GET /shares/{token}/download` - access a public share link

The current storage adapter writes locally for development. The API keeps storage
behind an adapter so RustFS or AWS S3 can replace it without changing ownership
checks or client routes. Share passwords are sent in the `X-Share-Password`
header so they do not appear in URLs or normal browser history.

## Start local infrastructure

Docker is optional for the default filesystem mode. To run PostgreSQL and
RustFS locally (optional S3 profile):

```bash
docker compose --profile s3 up -d
cp .env.example .env
set -a && source .env && set +a
cd backend
uvicorn app.main:app --reload
```

RustFS's S3 endpoint is available at `http://127.0.0.1:9000`. The local S3
credentials are development-only values.

## Production-readiness notes

See [SECURITY.md](SECURITY.md) for the threat model, implemented controls, and
known limitations. The current rate limiter is intentionally process-local;
replace it with shared infrastructure such as Redis before running multiple API
instances. Use versioned database migrations and a private S3 bucket for a
production deployment.

## Run backend tests

```bash
cd backend
python3 -m pip install -r requirements-dev.txt
pytest
```

## Engineering principles

- Authorization is enforced on the server, never only in the browser.
- File contents and secrets are never written to logs.
- Storage credentials stay behind the backend.
- Security behavior is covered by tests before it is expanded.
- Every significant design choice is documented and explainable.
