from datetime import datetime
from pydantic import BaseModel, Field


class BlockRequest(BaseModel):
    blocked_session_id: str = Field(..., min_length=1, max_length=128)


class BlockResponse(BaseModel):
    status: str
    blocked_session_id: str


class ReportRequest(BaseModel):
    reported_session_id: str = Field(..., min_length=1, max_length=128)
    conversation_id: str | None = Field(default=None, max_length=128)
    reason: str = Field(..., min_length=2, max_length=60)
    description: str | None = Field(default=None, max_length=500)


class ReportResponse(BaseModel):
    id: str
    status: str
    created_at: datetime
