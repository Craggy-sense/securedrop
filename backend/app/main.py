from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from .db import create_tables
from .config import settings
from .routes_auth import router as auth_router
from .routes_files import router as files_router
from .routes_shares import router as shares_router
from .storage import get_file_store
from .rate_limit import get_rate_limiter


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.auto_create_tables:
        create_tables()
    # Fail clearly during startup when an explicitly configured storage backend
    # is unavailable, rather than failing later on the first file request.
    get_file_store()
    get_rate_limiter()
    yield


app = FastAPI(
    title="SecureDrop API",
    description="Security-first controlled file sharing.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth_router)
app.include_router(files_router)
app.include_router(shares_router)


@app.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    """Report whether the application process is ready to receive requests."""

    return {"status": "ok"}
