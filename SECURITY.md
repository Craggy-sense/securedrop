# SecureDrop security model

## Assets

- User credentials and active sessions
- File contents and file metadata
- Share-link tokens and optional share passwords
- Audit history
- Object-storage credentials

## Threats and controls

| Threat | Control | Verification |
| --- | --- | --- |
| Password database compromise | Argon2 password hashes | Authentication tests never store plaintext passwords |
| Stolen session token | Only token hashes are stored; sessions expire and can be revoked | Login/logout tests |
| Insecure direct object reference | Every private file operation filters by authenticated owner | File ownership tests |
| Guessable share URL | 256-bit random token; only its SHA-256 hash is stored | Share-token implementation |
| Link replay after expiry/revocation | Server checks status on every request | Share-link tests |
| Download-limit race | PostgreSQL row lock around access decision and counter update | PostgreSQL integration coverage planned |
| Oversized upload | Streaming size limit and partial-file cleanup | Upload implementation |
| MIME spoofing | A small signature check must match the declared PDF, PNG, JPEG, or UTF-8 text type | File validation test |
| Public object-storage exposure | Backend-only storage credentials and server-side authorization | S3 adapter and deployment configuration |
| Misconfigured object storage | Storage is initialized through an explicit factory during application startup; permission and connectivity errors fail clearly | Storage adapter tests |
| Brute-force authentication | Per-IP in-memory rate limit for login and registration | Rate limiter unit coverage planned |
| Distributed brute-force protection | Optional Redis-backed atomic counter for multi-instance deployments | Redis-backed CI startup check |
| Secret leakage in logs | Audit metadata excludes passwords, raw tokens, and file contents | Audit helper contract |

## Known limitations before production

- The default rate limiter is process-local for simple local development. Multi-instance deployments should select the Redis-backed limiter and protect Redis with network controls and credentials.
- Local storage is suitable for development only; production should use private S3 buckets with least-privilege credentials.
- File signature validation is lightweight and does not detect malware. Production should add a dedicated malware-scanning pipeline and quarantine workflow.
- Local development can create tables at startup, while deployment-style environments can disable that behavior and require versioned Alembic migrations.
- Audit events are persisted but an administrative audit viewer is not implemented yet.
- The S3-compatible path has an emulator-backed round-trip test; a live RustFS/AWS integration test remains a deployment-stage check.
