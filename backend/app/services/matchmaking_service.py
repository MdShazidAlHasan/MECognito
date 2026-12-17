import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import secrets
import time
from fastapi import WebSocket, status

from app.services.session_service import GuestRecord, session_store

MAX_MESSAGE_LENGTH = 1000
RATE_LIMIT_WINDOW_SECONDS = 5.0
RATE_LIMIT_MAX_MESSAGES = 10
QUEUE_COOLDOWN_SECONDS = 0.35


@dataclass
class ConnectionInfo:
    """Tracks an active WebSocket connection and per-connection rate state."""

    session_id: str
    record: GuestRecord
    websocket: WebSocket
    msg_timestamps: deque[float] = field(default_factory=deque)
    last_queue_join: float = 0.0
    last_partner_id: str | None = None


class MatchmakingManager:
    """Coordinates live WebSocket connections, interest-aware queuing, and 1-to-1 relay."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._connections: dict[str, ConnectionInfo] = {}
        self._waiting_queue: list[str] = []
        self._pairs: dict[str, tuple[str, str]] = {}

    @staticmethod
    def _partner_payload(record: GuestRecord, shared_interests: list[str]) -> dict:
        return {
            "session_id": record.session_id,
            "anonymous_name": record.anonymous_name,
            "avatar": record.avatar,
            "department": record.department,
            "batch": record.batch,
            "shared_interests": shared_interests,
        }

    @staticmethod
    def _shared_interests(first: GuestRecord, second: GuestRecord) -> list[str]:
        second_set = {item.lower() for item in second.interests}
        return [item for item in first.interests if item.lower() in second_set]

    async def _send_batch(self, messages: list[tuple[WebSocket, dict]]) -> None:
        for ws, payload in messages:
            try:
                await ws.send_json(payload)
            except Exception:
                # Socket may close concurrently; cleanup happens in its own handler.
                pass

    def _remove_from_queue_locked(self, session_id: str) -> bool:
        if session_id in self._waiting_queue:
            self._waiting_queue.remove(session_id)
            return True
        return False

    def _unpair_locked(
        self,
        session_id: str,
        reason: str,
        notify_self: bool = False,
    ) -> list[tuple[WebSocket, dict]]:
        outbound: list[tuple[WebSocket, dict]] = []
        pair = self._pairs.pop(session_id, None)
        if not pair:
            return outbound

        partner_id, conversation_id = pair
        self._pairs.pop(partner_id, None)

        self_conn = self._connections.get(session_id)
        partner_conn = self._connections.get(partner_id)
        if self_conn:
            self_conn.last_partner_id = partner_id
            self_conn.last_queue_join = 0.0
            if notify_self:
                outbound.append(
                    (
                        self_conn.websocket,
                        {
                            "event": "chat_ended",
                            "conversation_id": conversation_id,
                            "reason": reason,
                        },
                    )
                )
        if partner_conn:
            partner_conn.last_partner_id = session_id
            partner_conn.last_queue_join = 0.0
            outbound.append(
                (
                    partner_conn.websocket,
                    {
                        "event": "partner_left",
                        "conversation_id": conversation_id,
                        "reason": reason,
                    },
                )
            )
        return outbound

    def _pick_candidate_locked(self, seeker: ConnectionInfo) -> str | None:
        seeker_interests = {item.lower() for item in seeker.record.interests}
        best_candidate: str | None = None
        best_score: tuple[int, int] = (-1, -1)

        for candidate_id in self._waiting_queue:
            if candidate_id == seeker.session_id or candidate_id in self._pairs:
                continue
            candidate = self._connections.get(candidate_id)
            if not candidate:
                continue
            if session_store.is_blocked(seeker.session_id, candidate_id):
                continue

            candidate_interests = {item.lower() for item in candidate.record.interests}
            shared_count = len(seeker_interests & candidate_interests)
            not_recent_partner = int(candidate_id != seeker.last_partner_id)
            score = (not_recent_partner, shared_count)

            if score > best_score:
                best_score = score
                best_candidate = candidate_id

        return best_candidate

    def _enqueue_or_match_locked(self, seeker_id: str) -> list[tuple[WebSocket, dict]]:
        seeker = self._connections.get(seeker_id)
        if not seeker:
            return []

        candidate_id = self._pick_candidate_locked(seeker)
        if candidate_id:
            self._remove_from_queue_locked(seeker_id)
            self._remove_from_queue_locked(candidate_id)
            partner = self._connections[candidate_id]
            conversation_id = f"conv_{secrets.token_hex(8)}"

            self._pairs[seeker_id] = (candidate_id, conversation_id)
            self._pairs[candidate_id] = (seeker_id, conversation_id)

            shared_for_seeker = self._shared_interests(seeker.record, partner.record)
            shared_for_partner = self._shared_interests(partner.record, seeker.record)

            return [
                (
                    seeker.websocket,
                    {
                        "event": "matched",
                        "conversation_id": conversation_id,
                        "partner": self._partner_payload(partner.record, shared_for_seeker),
                    },
                ),
                (
                    partner.websocket,
                    {
                        "event": "matched",
                        "conversation_id": conversation_id,
                        "partner": self._partner_payload(seeker.record, shared_for_partner),
                    },
                ),
            ]

        if seeker_id not in self._waiting_queue:
            self._waiting_queue.append(seeker_id)

        return [
            (
                seeker.websocket,
                {
                    "event": "queue_joined",
                    "waiting_count": len(self._waiting_queue),
                },
            )
        ]

    async def connect(self, record: GuestRecord, websocket: WebSocket) -> None:
        await websocket.accept()
        old_ws: WebSocket | None = None
        outbound: list[tuple[WebSocket, dict]] = []

        async with self._lock:
            existing = self._connections.get(record.session_id)
            if existing and existing.websocket is not websocket:
                self._remove_from_queue_locked(record.session_id)
                outbound.extend(
                    self._unpair_locked(record.session_id, reason="disconnected")
                )
                old_ws = existing.websocket

            self._connections[record.session_id] = ConnectionInfo(
                session_id=record.session_id,
                record=record,
                websocket=websocket,
            )

        if old_ws is not None:
            try:
                await old_ws.close(code=status.WS_1000_NORMAL_CLOSURE)
            except Exception:
                pass

        await self._send_batch(outbound)
        await self._send_batch(
            [
                (
                    websocket,
                    {
                        "event": "connection_status",
                        "status": "connected",
                        "session_id": record.session_id,
                        "anonymous_name": record.anonymous_name,
                    },
                )
            ]
        )

    async def disconnect_socket(self, session_id: str, websocket: WebSocket) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            current = self._connections.get(session_id)
            if not current or current.websocket is not websocket:
                return
            self._remove_from_queue_locked(session_id)
            outbound.extend(self._unpair_locked(session_id, reason="disconnected"))
            self._connections.pop(session_id, None)

        await self._send_batch(outbound)

    async def join_queue(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            conn = self._connections.get(session_id)
            if not conn:
                return
            if session_id in self._pairs:
                outbound.append(
                    (
                        conn.websocket,
                        {"event": "error", "message": "Already in an active conversation."},
                    )
                )
            else:
                now = time.monotonic()
                if (
                    session_id not in self._waiting_queue
                    and now - conn.last_queue_join < QUEUE_COOLDOWN_SECONDS
                ):
                    outbound.append(
                        (
                            conn.websocket,
                            {"event": "error", "message": "Please wait a moment before re-queuing."},
                        )
                    )
                else:
                    conn.last_queue_join = now
                    outbound.extend(self._enqueue_or_match_locked(session_id))

        await self._send_batch(outbound)

    async def leave_queue(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            conn = self._connections.get(session_id)
            self._remove_from_queue_locked(session_id)
            if conn:
                outbound.append((conn.websocket, {"event": "queue_left"}))

        await self._send_batch(outbound)

    async def next_stranger(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            conn = self._connections.get(session_id)
            if not conn:
                return
            outbound.extend(self._unpair_locked(session_id, reason="next"))
            conn.last_queue_join = time.monotonic()
            outbound.extend(self._enqueue_or_match_locked(session_id))

        await self._send_batch(outbound)

    async def disconnect_chat(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            conn = self._connections.get(session_id)
            self._remove_from_queue_locked(session_id)
            outbound.extend(
                self._unpair_locked(session_id, reason="disconnected", notify_self=True)
            )
            if conn and not outbound:
                outbound.append((conn.websocket, {"event": "queue_left"}))

        await self._send_batch(outbound)

    async def end_pair_if_active(
        self, session_a: str, session_b: str, reason: str = "blocked"
    ) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            pair = self._pairs.get(session_a)
            if pair and pair[0] == session_b:
                outbound.extend(
                    self._unpair_locked(session_a, reason=reason, notify_self=True)
                )

        await self._send_batch(outbound)

    async def send_message(self, session_id: str, raw_content: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        content = raw_content.strip()

        async with self._lock:
            conn = self._connections.get(session_id)
            if not conn:
                return

            if not content:
                outbound.append(
                    (conn.websocket, {"event": "error", "message": "Message cannot be empty."})
                )
            elif len(content) > MAX_MESSAGE_LENGTH:
                outbound.append(
                    (
                        conn.websocket,
                        {
                            "event": "error",
                            "message": f"Message exceeds {MAX_MESSAGE_LENGTH} character limit.",
                        },
                    )
                )
            elif session_id not in self._pairs:
                outbound.append(
                    (conn.websocket, {"event": "error", "message": "Not connected to a stranger."})
                )
            else:
                now = time.monotonic()
                while (
                    conn.msg_timestamps
                    and now - conn.msg_timestamps[0] > RATE_LIMIT_WINDOW_SECONDS
                ):
                    conn.msg_timestamps.popleft()

                if len(conn.msg_timestamps) >= RATE_LIMIT_MAX_MESSAGES:
                    outbound.append(
                        (
                            conn.websocket,
                            {
                                "event": "error",
                                "message": "You are sending messages too quickly. Please slow down.",
                            },
                        )
                    )
                else:
                    conn.msg_timestamps.append(now)
                    partner_id, conversation_id = self._pairs[session_id]
                    partner = self._connections.get(partner_id)
                    if partner:
                        outbound.append(
                            (
                                partner.websocket,
                                {
                                    "event": "message",
                                    "id": f"msg_{secrets.token_hex(6)}",
                                    "conversation_id": conversation_id,
                                    "sender_session_id": session_id,
                                    "content": content,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                },
                            )
                        )

        await self._send_batch(outbound)

    async def relay_typing(self, session_id: str, is_typing: bool) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        async with self._lock:
            pair = self._pairs.get(session_id)
            if pair:
                partner = self._connections.get(pair[0])
                if partner:
                    outbound.append(
                        (partner.websocket, {"event": "typing", "is_typing": is_typing})
                    )

        await self._send_batch(outbound)


matchmaking_manager = MatchmakingManager()
