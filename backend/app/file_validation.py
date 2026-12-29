from fastapi import UploadFile


SIGNATURE_SAMPLE_SIZE = 4096


async def has_valid_signature(upload: UploadFile, content_type: str) -> bool:
    """Validate a small content signature and rewind the upload for storage."""

    sample = await upload.read(SIGNATURE_SAMPLE_SIZE)
    await upload.seek(0)

    if content_type == "application/pdf":
        return sample.startswith(b"%PDF-")
    if content_type == "image/png":
        return sample.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return sample.startswith(b"\xff\xd8\xff")
    if content_type == "text/plain":
        return b"\x00" not in sample and _is_utf8(sample)
    return False


def _is_utf8(value: bytes) -> bool:
    try:
        value.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True
