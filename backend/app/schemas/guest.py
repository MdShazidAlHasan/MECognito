from datetime import datetime
from pydantic import BaseModel, Field


class GuestProfileOut(BaseModel):
    session_id: str
    anonymous_name: str
    avatar: str
    department: str | None = None
    batch: str | None = None
    interests: list[str] = Field(default_factory=list)
    created_at: datetime
    expires_at: datetime
    session_token: str | None = None


class GuestProfileUpdate(BaseModel):
    department: str | None = Field(default=None, max_length=60)
    batch: str | None = Field(default=None, max_length=30)
    interests: list[str] | None = Field(default=None, max_length=8)
