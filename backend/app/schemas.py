from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class FileResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_name: str
    content_type: str
    size_bytes: int
    created_at: datetime


class ShareCreateRequest(BaseModel):
    file_id: int = Field(gt=0)
    expires_in_seconds: int = Field(default=86400, ge=60, le=2_592_000)
    password: str | None = Field(default=None, min_length=12, max_length=128)
    max_downloads: int | None = Field(default=None, ge=1, le=100_000)


class ShareCreatedResponse(BaseModel):
    id: int
    token: str
    expires_at: datetime
    max_downloads: int | None


class ShareResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_id: int
    expires_at: datetime
    max_downloads: int | None
    download_count: int
    revoked_at: datetime | None
    created_at: datetime
