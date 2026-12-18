from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.api.guest import get_current_guest
from app.services.session_service import GuestRecord, session_store

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


class StoredMessageOut(BaseModel):
    id: str
    conversation_id: str
    sender_session_id: str
    content: str
    created_at: str


@router.get("/{conversation_id}/messages", response_model=list[StoredMessageOut])
def list_conversation_messages(
    conversation_id: str,
    record: GuestRecord = Depends(get_current_guest),
) -> list[StoredMessageOut]:
    messages = session_store.get_conversation_messages(
        conversation_id=conversation_id,
        requester_session_id=record.session_id,
    )
    if messages is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )
    return [StoredMessageOut(**item) for item in messages]
