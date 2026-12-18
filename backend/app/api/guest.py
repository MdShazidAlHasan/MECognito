import asyncio
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status

from app.config import settings
from app.schemas.guest import GuestProfileOut, GuestProfileUpdate
from app.services.matchmaking_service import matchmaking_manager
from app.services.session_service import GuestRecord, session_store

router = APIRouter(prefix="/api/guest", tags=["guest"])


def get_current_guest(
    guest_token: str | None = Cookie(default=None, alias=settings.session_cookie_name),
) -> GuestRecord:
    record = session_store.get_by_token(guest_token)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid guest session required",
        )
    return record


def _to_profile_out(record: GuestRecord) -> GuestProfileOut:
    return GuestProfileOut(
        session_id=record.session_id,
        anonymous_name=record.anonymous_name,
        avatar=record.avatar,
        department=record.department,
        batch=record.batch,
        interests=record.interests,
        created_at=record.created_at,
        expires_at=record.expires_at,
    )


@router.post("/session", response_model=GuestProfileOut, status_code=status.HTTP_201_CREATED)
def create_or_reuse_guest_session(
    response: Response,
    guest_token: str | None = Cookie(default=None, alias=settings.session_cookie_name),
) -> GuestProfileOut:
    existing = session_store.get_by_token(guest_token)
    if existing:
        return _to_profile_out(existing)

    raw_token, record = session_store.create_session()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return _to_profile_out(record)


@router.get("/me", response_model=GuestProfileOut)
async def get_my_profile(
    record: GuestRecord = Depends(get_current_guest),
) -> GuestProfileOut:
    return _to_profile_out(record)


@router.patch("/profile", response_model=GuestProfileOut)
async def update_my_profile(
    payload: GuestProfileUpdate,
    record: GuestRecord = Depends(get_current_guest),
) -> GuestProfileOut:
    updated = await asyncio.to_thread(
        session_store.update_profile,
        record=record,
        department=payload.department,
        batch=payload.batch,
        interests=payload.interests,
    )
    await matchmaking_manager.refresh_record(updated)
    return _to_profile_out(updated)
