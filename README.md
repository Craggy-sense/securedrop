# SecureDrop

SecureDrop is a security-first file-sharing service for uploads, private storage,
and controlled access links. It demonstrates authorization, secure token handling,
storage abstraction, and testable cloud-ready architecture.

## What it demonstrates

- Argon2 password hashing and opaque, revocable bearer sessions
- Server-side ownership checks for every private file operation
- Streaming uploads with a 10 MB limit and an allowlist of content types
- Lightweight file-signature checks to reject obvious MIME spoofing
- Share links with expiration, optional password protection, download limits, and revocation
- Hashed share tokens: the raw token is returned once and never stored
- Audit records for security-relevant share events
- Security headers and an explicit CORS policy
- Local filesystem development with a PostgreSQL- and S3-compatible storage path
- Automated backend tests, frontend type-checking, and CI
- Optional Redis-backed rate limiting for multi-instance deployments

## Architecture

```mermaid
flowchart LR
  Browser[React + TypeScript] -->|Bearer session| API[FastAPI API]
  API --> DB[(SQLite or PostgreSQL)]
  API --> Store[Storage adapter]
  Store --> Local[Local filesystem]
  Store -. optional .-> S3[RustFS or AWS S3]
  API --> Audit[Audit records]
```

The browser never receives storage credentials. The API owns authentication,
authorization, token validation, and storage access. Storage is initialized through
an explicit factory during application startup, so a broken S3 configuration fails
with a clear startup error instead of appearing later as an upload failure.

## Local demo

### 1. Start the API

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`.

### 2. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173` and try this flow:

1. Register and log in.
2. Upload a PDF, PNG, JPEG, or `.txt` file.
3. Create a share link with an optional 12-character password.
4. Open the generated `/share/<token>` page in another tab.
5. Download with the password, then revoke the link from the dashboard.

### Optional PostgreSQL and S3-compatible storage

The default developer mode uses SQLite and the local filesystem. To run the
containerized dependencies:

```bash
docker compose up -d
```

For the optional S3-compatible profile, install or pull the RustFS image first,
then run:

```bash
docker compose --profile s3 up -d
cp .env.example .env
set -a && source .env && set +a
```

RustFS is available at `http://127.0.0.1:9000`; the development credentials in
`.env.example` are not production credentials.

For shared rate limiting, start Redis and select it explicitly:

```bash
docker compose --profile redis up -d
SECUREDROP_RATE_LIMIT_BACKEND=redis
SECUREDROP_REDIS_URL=redis://127.0.0.1:6379/0
```

Set `SECUREDROP_CORS_ORIGINS` to a comma-separated list containing only the
deployed frontend origin before exposing the API publicly.

### Database migrations

Local development auto-creates tables by default. For a deployment-style setup,
disable that behavior and run the versioned migration explicitly:

```bash
cd backend
SECUREDROP_AUTO_CREATE_TABLES=false .venv/bin/alembic upgrade head
SECUREDROP_AUTO_CREATE_TABLES=false .venv/bin/uvicorn app.main:app --reload
```

Create a future migration with `alembic revision --autogenerate -m "describe the change"`,
then review the generated SQL before applying it.

## API surface

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/health` | Readiness check |
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Issue a session |
| POST | `/auth/logout` | Revoke the current session |
| GET | `/auth/me` | Read the current user |
| POST | `/files` | Upload an owned file |
| GET | `/files` | List owned files |
| GET | `/files/{id}/download` | Download an owned file |
| DELETE | `/files/{id}` | Delete an owned file |
| POST | `/shares` | Create a controlled link |
| GET | `/shares` | List owned links |
| DELETE | `/shares/{id}` | Revoke an owned link |
| GET | `/shares/{token}/download` | Download through a public link |

## Verification

```bash
cd backend
pytest -q

cd ../frontend
npm run build
```

The current baseline is 18 backend tests plus a successful TypeScript/Vite
production build. GitHub Actions also verifies Alembic against PostgreSQL,
Redis-backed startup, and the PostgreSQL download-limit concurrency test.

## Security notes

See [SECURITY.md](SECURITY.md) for the threat model, implemented controls, and
known limitations. Before production use, replace the process-local rate limiter
with shared infrastructure, add versioned database migrations, use a private
bucket with least-privilege credentials, and configure TLS and secret management.

## Engineering principles

- Authorization is enforced on the server, never only in the browser.
- File contents, passwords, and raw share tokens are not written to logs.
- Storage credentials stay behind the backend.
- Security behavior is covered by tests before features are expanded.
- Design decisions are documented so the system is understandable and maintainable.
