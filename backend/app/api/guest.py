import asyncio
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status

from app.config import settings
from app.schemas.guest import GuestProfileOut, GuestProfileUpdate
from app.services.matchmaking_service import matchmaking_manager
from app.services.session_service import GuestRecord, session_store

router = APIRouter(prefix="/api/guest", tags=["guest"])


def _extract_guest_token(
    authorization: str | None,
    guest_cookie: str | None,
) -> str | None:
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip()
    return guest_cookie


def get_optional_guest(
    authorization: str | None = Header(default=None),
    guest_token: str | None = Cookie(default=None, alias=settings.session_cookie_name),
) -> GuestRecord | None:
    resolved_token = _extract_guest_token(authorization, guest_token)
    return session_store.get_by_token(resolved_token)


def get_current_guest(
    authorization: str | None = Header(default=None),
    guest_token: str | None = Cookie(default=None, alias=settings.session_cookie_name),
) -> GuestRecord:
    resolved_token = _extract_guest_token(authorization, guest_token)
    record = session_store.get_by_token(resolved_token)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid guest session required",
        )
    return record


def _to_profile_out(
    record: GuestRecord, session_token: str | None = None
) -> GuestProfileOut:
    return GuestProfileOut(
        session_id=record.session_id,
        anonymous_name=record.anonymous_name,
        avatar=record.avatar,
        department=record.department,
        batch=record.batch,
        interests=record.interests,
        created_at=record.created_at,
        expires_at=record.expires_at,
        session_token=session_token,
    )


@router.post("/session", response_model=GuestProfileOut, status_code=status.HTTP_201_CREATED)
def create_or_reuse_guest_session(
    response: Response,
    authorization: str | None = Header(default=None),
    guest_token: str | None = Cookie(default=None, alias=settings.session_cookie_name),
) -> GuestProfileOut:
    resolved_token = _extract_guest_token(authorization, guest_token)
    existing = session_store.get_by_token(resolved_token)
    if existing:
        return _to_profile_out(existing, session_token=resolved_token)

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
    return _to_profile_out(record, session_token=raw_token)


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
