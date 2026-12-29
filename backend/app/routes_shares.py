from datetime import UTC, datetime, timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import record_audit
from .auth import get_current_user
from .db import get_db
from .models import FileRecord, ShareLink, User
from .schemas import ShareCreateRequest, ShareCreatedResponse, ShareResponse
from .security import hash_token, issue_share_token
from .storage import get_file_store


router = APIRouter(prefix="/shares", tags=["sharing"])
password_hasher = PasswordHasher()


def utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def owned_file(file_id: int, user: User, db: Session) -> FileRecord:
    file = db.scalar(
        select(FileRecord).where(FileRecord.id == file_id, FileRecord.owner_id == user.id)
    )
    if file is None:
        raise HTTPException(status_code=404, detail="File not found")
    return file


def valid_share_password(password_hash: str, supplied_password: str | None) -> bool:
    if supplied_password is None:
        return False
    try:
        return password_hasher.verify(password_hash, supplied_password)
    except VerifyMismatchError:
        return False


@router.post("", response_model=ShareCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_share(
    payload: ShareCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareCreatedResponse:
    file = owned_file(payload.file_id, user, db)
    raw_token, token_hash = issue_share_token()
    expires_at = datetime.now(UTC) + timedelta(seconds=payload.expires_in_seconds)
    share = ShareLink(
        file_id=file.id,
        owner_id=user.id,
        token_hash=token_hash,
        password_hash=password_hasher.hash(payload.password) if payload.password else None,
        expires_at=expires_at,
        max_downloads=payload.max_downloads,
    )
    db.add(share)
    db.flush()
    record_audit(
        db,
        event_type="share.created",
        resource_type="share",
        resource_id=share.id,
        actor_id=user.id,
        outcome="success",
        safe_metadata={"file_id": file.id, "password_protected": bool(payload.password)},
    )
    db.commit()
    return ShareCreatedResponse(
        id=share.id,
        token=raw_token,
        expires_at=expires_at,
        max_downloads=share.max_downloads,
    )


@router.get("", response_model=list[ShareResponse])
def list_shares(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(ShareLink)
        .where(ShareLink.owner_id == user.id)
        .order_by(ShareLink.created_at.desc())
    ).all()


@router.delete("/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share(
    share_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    share = db.scalar(select(ShareLink).where(ShareLink.id == share_id, ShareLink.owner_id == user.id))
    if share is None:
        raise HTTPException(status_code=404, detail="Share link not found")
    share.revoked_at = datetime.now(UTC)
    record_audit(
        db,
        event_type="share.revoked",
        resource_type="share",
        resource_id=share.id,
        actor_id=user.id,
        outcome="success",
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{token}/download")
def download_shared_file(
    token: str,
    x_share_password: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    share = db.scalar(
        select(ShareLink)
        .where(ShareLink.token_hash == hash_token(token))
        .with_for_update()
    )
    now = datetime.now(UTC)
    if share is None:
        raise HTTPException(status_code=404, detail="Share link not found")

    expires_at = utc(share.expires_at)
    if share.revoked_at is not None or expires_at <= now:
        record_audit(
            db,
            event_type="share.download",
            resource_type="share",
            resource_id=share.id,
            outcome="denied",
            safe_metadata={"reason": "revoked_or_expired"},
        )
        db.commit()
        raise HTTPException(status_code=410, detail="Share link is no longer active")
    if share.max_downloads is not None and share.download_count >= share.max_downloads:
        record_audit(
            db,
            event_type="share.download",
            resource_type="share",
            resource_id=share.id,
            outcome="denied",
            safe_metadata={"reason": "download_limit"},
        )
        db.commit()
        raise HTTPException(status_code=410, detail="Download limit reached")
    if share.password_hash is not None and not valid_share_password(
        share.password_hash, x_share_password
    ):
        record_audit(
            db,
            event_type="share.download",
            resource_type="share",
            resource_id=share.id,
            outcome="denied",
            safe_metadata={"reason": "invalid_share_password"},
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Share password is invalid")

    share.download_count += 1
    record_audit(
        db,
        event_type="share.download",
        resource_type="share",
        resource_id=share.id,
        outcome="success",
        safe_metadata={"download_number": share.download_count},
    )
    db.commit()

    file = share.file
    response = get_file_store().download_response(file.storage_key, file.content_type, file.original_name)
    if response is None:
        raise HTTPException(status_code=404, detail="File content is unavailable")
    return response
