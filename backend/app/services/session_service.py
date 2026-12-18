import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, or_, select

from app.config import settings
from app.db import get_db_session
from app.models import (
    BlockModel,
    ConversationModel,
    GuestSessionModel,
    MessageModel,
    PollVoteModel,
    ReportModel,
)
from app.services.poll_catalog import POLL_BY_ID, POLLS, PollDefinition

ADJECTIVES = [
    "Spicy",
    "Crispy",
    "Steamy",
    "Garam",
    "Jhal",
    "Mishti",
    "Tangy",
    "Smoky",
    "Desi",
    "Toasty",
    "Zesty",
    "Bhuna",
    "Syrupy",
    "Golden",
    "Saucy",
    "Peppy",
]

BENGALI_FOODS = [
    "Kacchi",
    "Khichuri",
    "Ilish",
    "Shingara",
    "Fuchka",
    "Chotpoti",
    "Tehari",
    "Dalpuri",
    "Haleem",
    "Panta",
]

BENGALI_VEGETABLES = [
    "Begun",
    "Aloo",
    "Potol",
    "Korola",
    "Lau",
    "Kumra",
    "Dherosh",
    "Mula",
    "Shim",
    "Kochu",
]

BENGALI_DESSERTS = [
    "Roshogolla",
    "Chomchom",
    "Mishti Doi",
    "Payesh",
    "Sandesh",
    "Jilapi",
    "Kalojam",
    "Roshmalai",
    "Patishapta",
    "Pitha",
]

NOUNS = [*BENGALI_FOODS, *BENGALI_VEGETABLES, *BENGALI_DESSERTS]

AVATARS = ["🍛", "🥟", "🍮", "🍆", "🌶️", "🥭", "🍵", "🍲", "🍯", "🧁"]


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass
class GuestRecord:
    session_id: str
    token_hash: str
    anonymous_name: str
    avatar: str
    created_at: datetime
    expires_at: datetime
    last_seen: datetime
    department: str | None = None
    batch: str | None = None
    interests: list[str] = field(default_factory=list)


class DatabaseSessionStore:
    """SQLAlchemy-backed store for guest sessions, conversations, messages, and moderation."""

    @staticmethod
    def hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def _generate_identity() -> tuple[str, str]:
        name = f"{secrets.choice(ADJECTIVES)} {secrets.choice(NOUNS)} #{secrets.randbelow(9000) + 1000}"
        avatar = secrets.choice(AVATARS)
        return name, avatar

    @staticmethod
    def _to_record(model: GuestSessionModel) -> GuestRecord:
        return GuestRecord(
            session_id=model.session_id,
            token_hash=model.token_hash,
            anonymous_name=model.anonymous_name,
            avatar=model.avatar,
            department=model.department,
            batch=model.batch,
            interests=list(model.interests or []),
            created_at=_ensure_utc(model.created_at),
            expires_at=_ensure_utc(model.expires_at),
            last_seen=_ensure_utc(model.last_seen),
        )

    def create_session(self) -> tuple[str, GuestRecord]:
        raw_token = secrets.token_urlsafe(32)
        token_hash = self.hash_token(raw_token)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=settings.session_ttl_hours)
        name, avatar = self._generate_identity()
        session_id = f"gs_{secrets.token_hex(8)}"

        with get_db_session() as db:
            model = GuestSessionModel(
                session_id=session_id,
                token_hash=token_hash,
                anonymous_name=name,
                avatar=avatar,
                interests=[],
                created_at=now,
                expires_at=expires_at,
                last_seen=now,
            )
            db.add(model)
            db.commit()
            db.refresh(model)
            return raw_token, self._to_record(model)

    def get_by_token(self, raw_token: str | None) -> GuestRecord | None:
        if not raw_token:
            return None
        token_hash = self.hash_token(raw_token)
        now = datetime.now(timezone.utc)

        with get_db_session() as db:
            model = db.scalar(
                select(GuestSessionModel).where(
                    GuestSessionModel.token_hash == token_hash
                )
            )
            if not model:
                return None
            if _ensure_utc(model.expires_at) <= now:
                db.delete(model)
                db.commit()
                return None
            model.last_seen = now
            db.commit()
            db.refresh(model)
            return self._to_record(model)

    def get_by_session_id(self, session_id: str) -> GuestRecord | None:
        with get_db_session() as db:
            model = db.get(GuestSessionModel, session_id)
            return self._to_record(model) if model else None

    def update_profile(
        self,
        record: GuestRecord,
        department: str | None,
        batch: str | None,
        interests: list[str] | None,
    ) -> GuestRecord:
        with get_db_session() as db:
            model = db.get(GuestSessionModel, record.session_id)
            if not model:
                return record
            if department is not None:
                model.department = department.strip() or None
            if batch is not None:
                model.batch = batch.strip() or None
            if interests is not None:
                cleaned = [item.strip() for item in interests if item.strip()]
                model.interests = list(dict.fromkeys(cleaned))[:8]
            db.commit()
            db.refresh(model)
            return self._to_record(model)

    def add_block(self, blocker_id: str, blocked_id: str) -> None:
        with get_db_session() as db:
            existing = db.scalar(
                select(BlockModel).where(
                    BlockModel.blocker_session_id == blocker_id,
                    BlockModel.blocked_session_id == blocked_id,
                )
            )
            if existing:
                return
            db.add(
                BlockModel(
                    blocker_session_id=blocker_id,
                    blocked_session_id=blocked_id,
                    created_at=datetime.now(timezone.utc),
                )
            )
            db.commit()

    def is_blocked(self, session_a: str, session_b: str) -> bool:
        """Return True if either session has blocked the other."""
        with get_db_session() as db:
            row = db.scalar(
                select(BlockModel.id).where(
                    or_(
                        (BlockModel.blocker_session_id == session_a)
                        & (BlockModel.blocked_session_id == session_b),
                        (BlockModel.blocker_session_id == session_b)
                        & (BlockModel.blocked_session_id == session_a),
                    )
                )
            )
            return row is not None

    def add_report(
        self,
        reporter_id: str,
        reported_id: str,
        conversation_id: str | None,
        reason: str,
        description: str | None,
    ) -> dict:
        report_id = f"rep_{secrets.token_hex(6)}"
        now = datetime.now(timezone.utc)
        clean_reason = reason.strip()
        clean_desc = description.strip() if description else None

        with get_db_session() as db:
            model = ReportModel(
                id=report_id,
                reporter_session_id=reporter_id,
                reported_session_id=reported_id,
                conversation_id=conversation_id,
                reason=clean_reason,
                description=clean_desc,
                status="pending",
                created_at=now,
            )
            db.add(model)
            db.commit()

        return {
            "id": report_id,
            "reporter_session_id": reporter_id,
            "reported_session_id": reported_id,
            "conversation_id": conversation_id,
            "reason": clean_reason,
            "description": clean_desc,
            "created_at": now,
            "status": "pending",
        }

    def create_conversation(
        self, conversation_id: str, participant_a: str, participant_b: str
    ) -> None:
        with get_db_session() as db:
            db.add(
                ConversationModel(
                    id=conversation_id,
                    participant_a=participant_a,
                    participant_b=participant_b,
                    started_at=datetime.now(timezone.utc),
                )
            )
            db.commit()

    def end_conversation(self, conversation_id: str, reason: str) -> None:
        with get_db_session() as db:
            conv = db.get(ConversationModel, conversation_id)
            if conv and conv.ended_at is None:
                conv.ended_at = datetime.now(timezone.utc)
                conv.end_reason = reason
                db.commit()

    def save_message(
        self,
        message_id: str,
        conversation_id: str,
        sender_session_id: str,
        content: str,
        created_at: datetime,
    ) -> None:
        with get_db_session() as db:
            db.add(
                MessageModel(
                    id=message_id,
                    conversation_id=conversation_id,
                    sender_session_id=sender_session_id,
                    content=content,
                    created_at=created_at,
                )
            )
            db.commit()

    def get_conversation_messages(
        self, conversation_id: str, requester_session_id: str
    ) -> list[dict] | None:
        """Return messages for a conversation if requester is a participant, else None."""
        with get_db_session() as db:
            conv = db.get(ConversationModel, conversation_id)
            if not conv or requester_session_id not in (
                conv.participant_a,
                conv.participant_b,
            ):
                return None

            rows = db.scalars(
                select(MessageModel)
                .where(MessageModel.conversation_id == conversation_id)
                .order_by(MessageModel.created_at.asc())
            ).all()
            return [
                {
                    "id": row.id,
                    "conversation_id": row.conversation_id,
                    "sender_session_id": row.sender_session_id,
                    "content": row.content,
                    "created_at": _ensure_utc(row.created_at).isoformat(),
                }
                for row in rows
            ]

    def get_recent_active_session_ids(self, window_seconds: int = 300) -> set[str]:
        """Return non-expired guest session IDs seen within the recent activity window."""
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(seconds=window_seconds)
        with get_db_session() as db:
            rows = db.scalars(
                select(GuestSessionModel.session_id).where(
                    GuestSessionModel.last_seen >= cutoff,
                    GuestSessionModel.expires_at > now,
                )
            ).all()
            return set(rows)

    def _build_poll_payload(
        self, db, poll: PollDefinition, session_id: str | None
    ) -> dict:
        rows = db.execute(
            select(PollVoteModel.choice, func.count(PollVoteModel.id))
            .where(PollVoteModel.poll_id == poll.id)
            .group_by(PollVoteModel.choice)
        ).all()
        counts = {"A": 0, "B": 0}
        for choice, count in rows:
            if choice in counts:
                counts[choice] = int(count)

        user_choice: str | None = None
        if session_id:
            user_choice = db.scalar(
                select(PollVoteModel.choice).where(
                    PollVoteModel.poll_id == poll.id,
                    PollVoteModel.session_id == session_id,
                )
            )

        return {
            "id": poll.id,
            "category": poll.category,
            "question": poll.question,
            "option_a": poll.option_a,
            "option_b": poll.option_b,
            "votes_a": counts["A"],
            "votes_b": counts["B"],
            "total_votes": counts["A"] + counts["B"],
            "user_choice": user_choice,
        }

    def get_poll_by_id(
        self, poll_id: int, session_id: str | None = None
    ) -> dict | None:
        """Return a specific poll with live counts and optional user vote."""
        poll = POLL_BY_ID.get(poll_id)
        if not poll:
            return None
        with get_db_session() as db:
            return self._build_poll_payload(db, poll, session_id)

    def get_random_poll(
        self, session_id: str | None, exclude_poll_id: int | None = None
    ) -> dict:
        """Pick a random poll, prioritizing polls the session has not voted on yet."""
        with get_db_session() as db:
            voted_ids: set[int] = set()
            if session_id:
                voted_ids = set(
                    db.scalars(
                        select(PollVoteModel.poll_id).where(
                            PollVoteModel.session_id == session_id
                        )
                    ).all()
                )

            unvoted = [
                p for p in POLLS if p.id not in voted_ids and p.id != exclude_poll_id
            ]
            pool = unvoted or [p for p in POLLS if p.id != exclude_poll_id] or list(POLLS)
            selected = secrets.choice(pool)
            return self._build_poll_payload(db, selected, session_id)

    def cast_poll_vote(
        self, poll_id: int, session_id: str, choice: str
    ) -> dict | None:
        """Record or update a session's vote for a poll and return updated counts."""
        poll = POLL_BY_ID.get(poll_id)
        if not poll:
            return None

        now = datetime.now(timezone.utc)
        with get_db_session() as db:
            existing = db.scalar(
                select(PollVoteModel).where(
                    PollVoteModel.poll_id == poll_id,
                    PollVoteModel.session_id == session_id,
                )
            )
            if existing:
                existing.choice = choice
                existing.created_at = now
            else:
                db.add(
                    PollVoteModel(
                        poll_id=poll_id,
                        session_id=session_id,
                        choice=choice,
                        created_at=now,
                    )
                )
            db.commit()
            return self._build_poll_payload(db, poll, session_id)


session_store = DatabaseSessionStore()
