import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.guest import get_current_guest, get_optional_guest
from app.schemas.polls import PollOut, PollVoteRequest, StatsOut
from app.services.matchmaking_service import matchmaking_manager
from app.services.session_service import GuestRecord, session_store

router = APIRouter(prefix="/api", tags=["polls", "stats"])


@router.get("/stats", response_model=StatsOut)
async def get_live_stats(
    _: GuestRecord | None = Depends(get_optional_guest),
) -> StatsOut:
    ws_ids, waiting_count, paired_count = matchmaking_manager.get_snapshot_counts()
    recent_ids = await asyncio.to_thread(session_store.get_recent_active_session_ids)
    active_users = len(ws_ids | recent_ids)
    return StatsOut(
        active_users=active_users,
        in_chat_users=paired_count,
        waiting_users=waiting_count,
    )


@router.get("/polls/random", response_model=PollOut)
async def get_random_poll(
    exclude_id: int | None = Query(default=None),
    record: GuestRecord | None = Depends(get_optional_guest),
) -> PollOut:
    session_id = record.session_id if record else None
    payload = await asyncio.to_thread(
        session_store.get_random_poll,
        session_id=session_id,
        exclude_poll_id=exclude_id,
    )
    return PollOut(**payload)


@router.post("/polls/{poll_id}/vote", response_model=PollOut)
async def vote_on_poll(
    poll_id: int,
    payload: PollVoteRequest,
    record: GuestRecord = Depends(get_current_guest),
) -> PollOut:
    updated = await asyncio.to_thread(
        session_store.cast_poll_vote,
        poll_id=poll_id,
        session_id=record.session_id,
        choice=payload.choice,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Poll not found",
        )
    await matchmaking_manager.broadcast_poll_update(
        poll_id=poll_id,
        voter_session_id=record.session_id,
        votes_a=updated["votes_a"],
        votes_b=updated["votes_b"],
        total_votes=updated["total_votes"],
    )
    return PollOut(**updated)
