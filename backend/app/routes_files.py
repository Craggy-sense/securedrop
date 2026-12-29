from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import get_current_user
from .db import get_db
from .file_validation import has_valid_signature
from .models import FileRecord, User
from .schemas import FileResponseModel
from .storage import get_file_store


router = APIRouter(prefix="/files", tags=["files"])
MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "text/plain",
}


@router.post("", response_model=FileResponseModel, status_code=status.HTTP_201_CREATED)
async def upload_file(
    upload: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileRecord:
    filename = Path(upload.filename or "").name
    if not filename or filename in {".", ".."}:
        raise HTTPException(status_code=400, detail="A valid filename is required")
    if upload.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="File type is not allowed")
    if not await has_valid_signature(upload, upload.content_type):
        raise HTTPException(status_code=415, detail="File signature does not match its content type")

    try:
        storage_key, size_bytes = await get_file_store().save(upload, max_size=MAX_FILE_SIZE)
    except ValueError:
        raise HTTPException(status_code=413, detail="File is too large")

    record = FileRecord(
        owner_id=user.id,
        storage_key=storage_key,
        original_name=filename,
        content_type=upload.content_type,
        size_bytes=size_bytes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("", response_model=list[FileResponseModel])
def list_files(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(FileRecord)
        .where(FileRecord.owner_id == user.id)
        .order_by(FileRecord.created_at.desc())
    ).all()


def get_owned_file(file_id: int, user: User, db: Session) -> FileRecord:
    record = db.scalar(
        select(FileRecord).where(FileRecord.id == file_id, FileRecord.owner_id == user.id)
    )
    if record is None:
        raise HTTPException(status_code=404, detail="File not found")
    return record


@router.get("/{file_id}/download")
def download_file(
    file_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = get_owned_file(file_id, user, db)
    response = get_file_store().download_response(
        record.storage_key, record.content_type, record.original_name
    )
    if response is None:
        raise HTTPException(status_code=404, detail="File content is unavailable")
    return response


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(
    file_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = get_owned_file(file_id, user, db)
    get_file_store().delete(record.storage_key)
    db.delete(record)
    db.commit()
