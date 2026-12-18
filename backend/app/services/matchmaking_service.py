import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import secrets
import threading
import time
from fastapi import WebSocket, status

from app.services.poll_catalog import POLLS
from app.services.profanity import censor_message
from app.services.session_service import GuestRecord, session_store

MAX_MESSAGE_LENGTH = 1000
RATE_LIMIT_WINDOW_SECONDS = 5.0
RATE_LIMIT_MAX_MESSAGES = 10
QUEUE_COOLDOWN_SECONDS = 0.35
POLL_MIN_MESSAGES = 10
POLL_MAX_MESSAGES = 40


def _random_poll_interval() -> int:
    return POLL_MIN_MESSAGES + secrets.randbelow(POLL_MAX_MESSAGES - POLL_MIN_MESSAGES + 1)


@dataclass
class ConversationPollState:
    """Tracks message count and upcoming random poll trigger for a conversation."""

    message_count: int = 0
    next_poll_at: int = field(default_factory=_random_poll_interval)
    shown_poll_ids: list[int] = field(default_factory=list)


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
        self._lock = threading.Lock()
        self._connections: dict[str, ConnectionInfo] = {}
        self._waiting_queue: list[str] = []
        self._pairs: dict[str, tuple[str, str]] = {}
        self._conv_state: dict[str, ConversationPollState] = {}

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
    ) -> tuple[list[tuple[WebSocket, dict]], str | None]:
        outbound: list[tuple[WebSocket, dict]] = []
        pair = self._pairs.pop(session_id, None)
        if not pair:
            return outbound, None

        partner_id, conversation_id = pair
        self._pairs.pop(partner_id, None)
        self._conv_state.pop(conversation_id, None)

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
        return outbound, conversation_id

    async def _close_conversations(
        self, ended_conversations: list[tuple[str, str]]
    ) -> None:
        for conv_id, reason in ended_conversations:
            await asyncio.to_thread(session_store.end_conversation, conv_id, reason)

    def _pick_candidate_locked(
        self, seeker: ConnectionInfo, blocked_ids: set[str]
    ) -> str | None:
        seeker_interests = {item.lower() for item in seeker.record.interests}
        best_candidate: str | None = None
        best_score: tuple[int, int] = (-1, -1)

        for candidate_id in self._waiting_queue:
            if (
                candidate_id == seeker.session_id
                or candidate_id in self._pairs
                or candidate_id in blocked_ids
            ):
                continue
            candidate = self._connections.get(candidate_id)
            if not candidate:
                continue

            candidate_interests = {item.lower() for item in candidate.record.interests}
            shared_count = len(seeker_interests & candidate_interests)
            not_recent_partner = int(candidate_id != seeker.last_partner_id)
            score = (not_recent_partner, shared_count)

            if score > best_score:
                best_score = score
                best_candidate = candidate_id

        return best_candidate

    async def _enqueue_or_match(self, seeker_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        created_conv: tuple[str, str, str] | None = None

        # Pre-check block relationships against waiting queue outside lock
        with self._lock:
            waiting_snapshot = list(self._waiting_queue)

        blocked_ids: set[str] = set()
        for candidate_id in waiting_snapshot:
            if candidate_id != seeker_id:
                is_blk = await asyncio.to_thread(
                    session_store.is_blocked, seeker_id, candidate_id
                )
                if is_blk:
                    blocked_ids.add(candidate_id)

        with self._lock:
            seeker = self._connections.get(seeker_id)
            if not seeker or seeker_id in self._pairs:
                return

            candidate_id = self._pick_candidate_locked(seeker, blocked_ids)
            if candidate_id:
                self._remove_from_queue_locked(seeker_id)
                self._remove_from_queue_locked(candidate_id)
                partner = self._connections[candidate_id]
                conversation_id = f"conv_{secrets.token_hex(8)}"

                self._pairs[seeker_id] = (candidate_id, conversation_id)
                self._pairs[candidate_id] = (seeker_id, conversation_id)
                self._conv_state[conversation_id] = ConversationPollState()
                created_conv = (conversation_id, seeker_id, candidate_id)

                shared_for_seeker = self._shared_interests(
                    seeker.record, partner.record
                )
                shared_for_partner = self._shared_interests(
                    partner.record, seeker.record
                )
                outbound = [
                    (
                        seeker.websocket,
                        {
                            "event": "matched",
                            "conversation_id": conversation_id,
                            "partner": self._partner_payload(
                                partner.record, shared_for_seeker
                            ),
                        },
                    ),
                    (
                        partner.websocket,
                        {
                            "event": "matched",
                            "conversation_id": conversation_id,
                            "partner": self._partner_payload(
                                seeker.record, shared_for_partner
                            ),
                        },
                    ),
                ]
            else:
                if seeker_id not in self._waiting_queue:
                    self._waiting_queue.append(seeker_id)
                outbound = [
                    (
                        seeker.websocket,
                        {
                            "event": "queue_joined",
                            "waiting_count": len(self._waiting_queue),
                        },
                    )
                ]

        if created_conv:
            await asyncio.to_thread(session_store.create_conversation, *created_conv)

        await self._send_batch(outbound)

    async def refresh_record(self, record: GuestRecord) -> None:
        with self._lock:
            conn = self._connections.get(record.session_id)
            if conn:
                conn.record = record

    async def connect(self, record: GuestRecord, websocket: WebSocket) -> None:
        await websocket.accept()
        old_ws: WebSocket | None = None
        outbound: list[tuple[WebSocket, dict]] = []
        ended: list[tuple[str, str]] = []

        with self._lock:
            existing = self._connections.get(record.session_id)
            if existing and existing.websocket is not websocket:
                self._remove_from_queue_locked(record.session_id)
                unpair_msgs, conv_id = self._unpair_locked(
                    record.session_id, reason="disconnected"
                )
                outbound.extend(unpair_msgs)
                if conv_id:
                    ended.append((conv_id, "disconnected"))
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

        await self._close_conversations(ended)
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
        ended: list[tuple[str, str]] = []

        with self._lock:
            current = self._connections.get(session_id)
            if not current or current.websocket is not websocket:
                return
            self._remove_from_queue_locked(session_id)
            unpair_msgs, conv_id = self._unpair_locked(session_id, reason="disconnected")
            outbound.extend(unpair_msgs)
            if conv_id:
                ended.append((conv_id, "disconnected"))
            self._connections.pop(session_id, None)

        await self._close_conversations(ended)
        await self._send_batch(outbound)

    async def join_queue(self, session_id: str) -> None:
        error_msg: list[tuple[WebSocket, dict]] = []
        should_match = False

        with self._lock:
            conn = self._connections.get(session_id)
            if not conn:
                return
            if session_id in self._pairs:
                error_msg.append(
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
                    error_msg.append(
                        (
                            conn.websocket,
                            {"event": "error", "message": "Please wait a moment before re-queuing."},
                        )
                    )
                else:
                    conn.last_queue_join = now
                    should_match = True

        if error_msg:
            await self._send_batch(error_msg)
            return

        if should_match:
            fresh_record = await asyncio.to_thread(
                session_store.get_by_session_id, session_id
            )
            if fresh_record:
                await self.refresh_record(fresh_record)
            await self._enqueue_or_match(session_id)

    async def leave_queue(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        with self._lock:
            conn = self._connections.get(session_id)
            self._remove_from_queue_locked(session_id)
            if conn:
                outbound.append((conn.websocket, {"event": "queue_left"}))

        await self._send_batch(outbound)

    async def next_stranger(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        ended: list[tuple[str, str]] = []
        should_match = False

        with self._lock:
            conn = self._connections.get(session_id)
            if not conn:
                return
            unpair_msgs, conv_id = self._unpair_locked(session_id, reason="next")
            outbound.extend(unpair_msgs)
            if conv_id:
                ended.append((conv_id, "next"))
            conn.last_queue_join = time.monotonic()
            should_match = True

        await self._close_conversations(ended)
        await self._send_batch(outbound)

        if should_match:
            await self._enqueue_or_match(session_id)

    async def disconnect_chat(self, session_id: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        ended: list[tuple[str, str]] = []

        with self._lock:
            conn = self._connections.get(session_id)
            self._remove_from_queue_locked(session_id)
            unpair_msgs, conv_id = self._unpair_locked(
                session_id, reason="disconnected", notify_self=True
            )
            outbound.extend(unpair_msgs)
            if conv_id:
                ended.append((conv_id, "disconnected"))
            if conn and not outbound:
                outbound.append((conn.websocket, {"event": "queue_left"}))

        await self._close_conversations(ended)
        await self._send_batch(outbound)

    async def end_pair_if_active(
        self, session_a: str, session_b: str, reason: str = "blocked"
    ) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        ended: list[tuple[str, str]] = []

        with self._lock:
            pair = self._pairs.get(session_a)
            if pair and pair[0] == session_b:
                unpair_msgs, conv_id = self._unpair_locked(
                    session_a, reason=reason, notify_self=True
                )
                outbound.extend(unpair_msgs)
                if conv_id:
                    ended.append((conv_id, reason))

        await self._close_conversations(ended)
        await self._send_batch(outbound)

    async def send_message(self, session_id: str, raw_content: str) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        to_persist: tuple[str, str, str, str, datetime] | None = None
        poll_to_emit: tuple[str, int, str, str] | None = None
        content = censor_message(raw_content.strip())

        with self._lock:
            conn = self._connections.get(session_id)
            if not conn:
                return

            if not content:
                outbound.append(
                    (conn.websocket, {"event": "error", "message": "Message cannot be empty."})
                )
            elif len(raw_content.strip()) > MAX_MESSAGE_LENGTH:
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
                now_mono = time.monotonic()
                while (
                    conn.msg_timestamps
                    and now_mono - conn.msg_timestamps[0] > RATE_LIMIT_WINDOW_SECONDS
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
                    conn.msg_timestamps.append(now_mono)
                    partner_id, conversation_id = self._pairs[session_id]
                    msg_id = f"msg_{secrets.token_hex(6)}"
                    created_at = datetime.now(timezone.utc)
                    to_persist = (
                        msg_id,
                        conversation_id,
                        session_id,
                        content,
                        created_at,
                    )
                    partner = self._connections.get(partner_id)
                    if partner:
                        outbound.append(
                            (
                                partner.websocket,
                                {
                                    "event": "message",
                                    "id": msg_id,
                                    "conversation_id": conversation_id,
                                    "sender_session_id": session_id,
                                    "content": content,
                                    "timestamp": created_at.isoformat(),
                                },
                            )
                        )

                    conv_state = self._conv_state.setdefault(
                        conversation_id, ConversationPollState()
                    )
                    conv_state.message_count += 1
                    if conv_state.message_count >= conv_state.next_poll_at:
                        conv_state.next_poll_at = (
                            conv_state.message_count + _random_poll_interval()
                        )
                        available = [
                            p for p in POLLS if p.id not in conv_state.shown_poll_ids
                        ] or list(POLLS)
                        chosen = secrets.choice(available)
                        conv_state.shown_poll_ids.append(chosen.id)
                        poll_to_emit = (
                            conversation_id,
                            chosen.id,
                            session_id,
                            partner_id,
                        )

        if to_persist:
            await asyncio.to_thread(session_store.save_message, *to_persist)

        if poll_to_emit:
            conv_id, poll_id, sender_id, partner_id = poll_to_emit
            poll_event_id = f"conv_poll_{secrets.token_hex(6)}"
            sender_poll, partner_poll = await asyncio.gather(
                asyncio.to_thread(session_store.get_poll_by_id, poll_id, sender_id),
                asyncio.to_thread(session_store.get_poll_by_id, poll_id, partner_id),
            )
            with self._lock:
                sender_conn = self._connections.get(sender_id)
                partner_conn = self._connections.get(partner_id)
                if sender_conn and sender_poll:
                    outbound.append(
                        (
                            sender_conn.websocket,
                            {
                                "event": "poll",
                                "id": poll_event_id,
                                "conversation_id": conv_id,
                                "poll": sender_poll,
                            },
                        )
                    )
                if partner_conn and partner_poll:
                    outbound.append(
                        (
                            partner_conn.websocket,
                            {
                                "event": "poll",
                                "id": poll_event_id,
                                "conversation_id": conv_id,
                                "poll": partner_poll,
                            },
                        )
                    )

        await self._send_batch(outbound)

    async def broadcast_poll_update(
        self,
        poll_id: int,
        voter_session_id: str,
        votes_a: int,
        votes_b: int,
        total_votes: int,
    ) -> None:
        """Notify an active chat partner when the other participant votes on a poll."""
        outbound: list[tuple[WebSocket, dict]] = []
        with self._lock:
            pair = self._pairs.get(voter_session_id)
            if pair:
                partner_id, conv_id = pair
                partner = self._connections.get(partner_id)
                if partner:
                    outbound.append(
                        (
                            partner.websocket,
                            {
                                "event": "poll_update",
                                "conversation_id": conv_id,
                                "poll_id": poll_id,
                                "votes_a": votes_a,
                                "votes_b": votes_b,
                                "total_votes": total_votes,
                            },
                        )
                    )

        await self._send_batch(outbound)

    async def relay_typing(self, session_id: str, is_typing: bool) -> None:
        outbound: list[tuple[WebSocket, dict]] = []
        with self._lock:
            pair = self._pairs.get(session_id)
            if pair:
                partner = self._connections.get(pair[0])
                if partner:
                    outbound.append(
                        (partner.websocket, {"event": "typing", "is_typing": is_typing})
                    )

        await self._send_batch(outbound)

    def get_snapshot_counts(self) -> tuple[set[str], int, int]:
        """Return active WebSocket session IDs, waiting queue count, and paired users count."""
        with self._lock:
            return (
                set(self._connections.keys()),
                len(self._waiting_queue),
                len(self._pairs),
            )


matchmaking_manager = MatchmakingManager()
