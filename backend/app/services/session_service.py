import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.config import settings

ADJECTIVES = [
    "Midnight",
    "Silent",
    "Curious",
    "Unknown",
    "Quiet",
    "Cosmic",
    "Neon",
    "Wanderer",
    "Hidden",
    "Misty",
]

NOUNS = [
    "Owl",
    "Coder",
    "Panda",
    "Explorer",
    "Falcon",
    "Fox",
    "Scholar",
    "Traveler",
    "Raven",
    "Stargazer",
]

AVATARS = ["🦉", "🐼", "🦊", "🦅", "🐈‍⬛", "🐙", "🐢", "🦋", "🐋", "🦄"]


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


class InMemorySessionStore:
    """Temporary in-memory session & moderation store until PostgreSQL is wired."""

    def __init__(self) -> None:
        self._by_token_hash: dict[str, GuestRecord] = {}
        self._blocks: dict[str, set[str]] = {}
        self._reports: list[dict] = []

    @staticmethod
    def hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def _generate_identity() -> tuple[str, str]:
        name = f"{secrets.choice(ADJECTIVES)} {secrets.choice(NOUNS)} #{secrets.randbelow(9000) + 1000}"
        avatar = secrets.choice(AVATARS)
        return name, avatar

    def create_session(self) -> tuple[str, GuestRecord]:
        raw_token = secrets.token_urlsafe(32)
        token_hash = self.hash_token(raw_token)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=settings.session_ttl_hours)
        name, avatar = self._generate_identity()
        record = GuestRecord(
            session_id=f"gs_{secrets.token_hex(8)}",
            token_hash=token_hash,
            anonymous_name=name,
            avatar=avatar,
            created_at=now,
            expires_at=expires_at,
            last_seen=now,
        )
        self._by_token_hash[token_hash] = record
        return raw_token, record

    def get_by_token(self, raw_token: str | None) -> GuestRecord | None:
        if not raw_token:
            return None
        token_hash = self.hash_token(raw_token)
        record = self._by_token_hash.get(token_hash)
        if not record:
            return None
        now = datetime.now(timezone.utc)
        if record.expires_at <= now:
            self._by_token_hash.pop(token_hash, None)
            return None
        record.last_seen = now
        return record

    def update_profile(
        self,
        record: GuestRecord,
        department: str | None,
        batch: str | None,
        interests: list[str] | None,
    ) -> GuestRecord:
        if department is not None:
            record.department = department.strip() or None
        if batch is not None:
            record.batch = batch.strip() or None
        if interests is not None:
            cleaned = [item.strip() for item in interests if item.strip()]
            record.interests = list(dict.fromkeys(cleaned))[:8]
        return record

    def add_block(self, blocker_id: str, blocked_id: str) -> None:
        self._blocks.setdefault(blocker_id, set()).add(blocked_id)

    def is_blocked(self, session_a: str, session_b: str) -> bool:
        """Return True if either session has blocked the other."""
        return (
            session_b in self._blocks.get(session_a, set())
            or session_a in self._blocks.get(session_b, set())
        )

    def add_report(
        self,
        reporter_id: str,
        reported_id: str,
        conversation_id: str | None,
        reason: str,
        description: str | None,
    ) -> dict:
        entry = {
            "id": f"rep_{secrets.token_hex(6)}",
            "reporter_session_id": reporter_id,
            "reported_session_id": reported_id,
            "conversation_id": conversation_id,
            "reason": reason.strip(),
            "description": description.strip() if description else None,
            "created_at": datetime.now(timezone.utc),
            "status": "pending",
        }
        self._reports.append(entry)
        return entry


session_store = InMemorySessionStore()
