import asyncio
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.guest import get_current_guest
from app.schemas.moderation import (
    BlockRequest,
    BlockResponse,
    ReportRequest,
    ReportResponse,
)
from app.services.matchmaking_service import matchmaking_manager
from app.services.session_service import GuestRecord, session_store

router = APIRouter(prefix="/api", tags=["moderation"])


@router.post("/block", response_model=BlockResponse)
async def block_visitor(
    payload: BlockRequest,
    record: GuestRecord = Depends(get_current_guest),
) -> BlockResponse:
    if payload.blocked_session_id == record.session_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot block your own session",
        )
    await asyncio.to_thread(
        session_store.add_block, record.session_id, payload.blocked_session_id
    )
    await matchmaking_manager.end_pair_if_active(
        record.session_id, payload.blocked_session_id, reason="blocked"
    )
    return BlockResponse(status="blocked", blocked_session_id=payload.blocked_session_id)


@router.post("/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def report_visitor(
    payload: ReportRequest,
    record: GuestRecord = Depends(get_current_guest),
) -> ReportResponse:
    if payload.reported_session_id == record.session_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot report your own session",
        )
    entry = session_store.add_report(
        reporter_id=record.session_id,
        reported_id=payload.reported_session_id,
        conversation_id=payload.conversation_id,
        reason=payload.reason,
        description=payload.description,
    )
    return ReportResponse(
        id=entry["id"],
        status=entry["status"],
        created_at=entry["created_at"],
    )
