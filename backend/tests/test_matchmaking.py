import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.db import configure_database, get_db_session
from app.main import app
from app.models import (
    BlockModel,
    ConversationModel,
    GuestSessionModel,
    MessageModel,
    PollVoteModel,
    ReportModel,
)
from app.services import chatbot_service
from app.services.matchmaking_service import matchmaking_manager
from app.services.poll_catalog import POLLS
from app.services.session_service import ADJECTIVES, AVATARS, NOUNS


class MatchmakingWebSocketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls._tmp.close()
        configure_database(f"sqlite:///{cls._tmp.name}")
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        from app.db import engine

        engine.dispose()
        if os.path.exists(cls._tmp.name):
            os.remove(cls._tmp.name)

    def setUp(self) -> None:
        with get_db_session() as db:
            db.query(MessageModel).delete()
            db.query(ConversationModel).delete()
            db.query(BlockModel).delete()
            db.query(PollVoteModel).delete()
            db.query(ReportModel).delete()
            db.query(GuestSessionModel).delete()
            db.commit()

        self.client.cookies.clear()
        matchmaking_manager.reset_state()

    def _create_user(
        self, interests: list[str] | None = None, department: str | None = None
    ) -> tuple[str, dict]:
        self.client.cookies.clear()
        res = self.client.post("/api/guest/session")
        self.assertEqual(res.status_code, 201)
        token = res.cookies.get("mecognito_guest")
        self.assertIsNotNone(token)
        assert token is not None
        if interests is not None or department is not None:
            patch_res = self.client.patch(
                "/api/guest/profile",
                json={"interests": interests or [], "department": department},
                cookies={"mecognito_guest": token},
            )
            self.assertEqual(patch_res.status_code, 200)
            profile = patch_res.json()
        else:
            profile = res.json()
        self.client.cookies.clear()
        return token, profile

    def test_generated_identity_uses_bengali_food_lists(self) -> None:
        _, profile = self._create_user()
        name = profile["anonymous_name"]
        prefix, _, suffix = name.rpartition(" #")
        self.assertTrue(suffix.isdigit() and len(suffix) == 4)
        adj, noun = prefix.split(" ", 1)
        self.assertIn(adj, ADJECTIVES)
        self.assertIn(noun, NOUNS)
        self.assertIn(profile["avatar"], AVATARS)

    def test_bearer_and_query_token_auth_without_cookies(self) -> None:
        self.client.cookies.clear()
        res1 = self.client.post("/api/guest/session")
        self.assertEqual(res1.status_code, 201)
        token1 = res1.json().get("session_token")
        self.assertTrue(token1)

        self.client.cookies.clear()
        patch_res = self.client.patch(
            "/api/guest/profile",
            json={"interests": ["Coding"], "department": "CSE"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["department"], "CSE")

        self.client.cookies.clear()
        with self.client.websocket_connect(f"/ws/chat?token={token1}") as ws:
            msg = ws.receive_json()
            self.assertEqual(msg["event"], "connection_status")
            self.assertEqual(msg["session_id"], res1.json()["session_id"])

    def test_websocket_rejects_unauthenticated_client(self) -> None:
        self.client.cookies.clear()
        with self.assertRaises(Exception):
            with self.client.websocket_connect("/ws/chat"):
                pass

    def test_interest_matchmaking_relay_persistence_and_next(self) -> None:
        t1, p1 = self._create_user(interests=["Coding", "Music"], department="CSE")
        t2, p2 = self._create_user(interests=["Gaming"])
        t3, p3 = self._create_user(interests=["Coding", "Campus Life"], department="EEE")

        with self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t1}
        ) as ws1, self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t2}
        ) as ws2, self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t3}
        ) as ws3:
            self.assertEqual(ws1.receive_json()["event"], "connection_status")
            self.assertEqual(ws2.receive_json()["event"], "connection_status")
            self.assertEqual(ws3.receive_json()["event"], "connection_status")

            ws2.send_json({"event": "join_queue"})
            self.assertEqual(ws2.receive_json()["event"], "queue_joined")

            ws3.send_json({"event": "join_queue"})
            m2 = ws2.receive_json()
            m3 = ws3.receive_json()
            self.assertEqual(m2["event"], "matched")
            self.assertEqual(m3["event"], "matched")
            conv_id = m2["conversation_id"]
            self.assertEqual(conv_id, m3["conversation_id"])
            self.assertEqual(m2["partner"]["session_id"], p3["session_id"])

            ws2.send_json({"event": "typing", "is_typing": True})
            self.assertEqual(
                ws3.receive_json(), {"event": "typing", "is_typing": True}
            )

            ws2.send_json({"event": "send_message", "content": "Hello from MEC!"})
            relayed = ws3.receive_json()
            self.assertEqual(relayed["event"], "message")
            self.assertEqual(relayed["content"], "Hello from MEC!")
            self.assertEqual(relayed["conversation_id"], conv_id)

            hist_res = self.client.get(
                f"/api/conversations/{conv_id}/messages",
                cookies={"mecognito_guest": t3},
            )
            self.assertEqual(hist_res.status_code, 200)
            hist = hist_res.json()
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["content"], "Hello from MEC!")
            self.assertEqual(hist[0]["sender_session_id"], p2["session_id"])

            outsider_res = self.client.get(
                f"/api/conversations/{conv_id}/messages",
                cookies={"mecognito_guest": t1},
            )
            self.assertEqual(outsider_res.status_code, 404)

            ws1.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "queue_joined")

            ws3.send_json({"event": "next_stranger"})
            left = ws2.receive_json()
            self.assertEqual(left["event"], "partner_left")
            self.assertEqual(left["reason"], "next")

            with get_db_session() as db:
                conv_row = db.get(ConversationModel, conv_id)
                self.assertIsNotNone(conv_row)
                assert conv_row is not None
                self.assertEqual(conv_row.end_reason, "next")
                self.assertIsNotNone(conv_row.ended_at)

            m1 = ws1.receive_json()
            m3_new = ws3.receive_json()
            self.assertEqual(m1["event"], "matched")
            self.assertEqual(m3_new["event"], "matched")
            self.assertEqual(m1["partner"]["session_id"], p3["session_id"])
            self.assertEqual(m1["partner"]["shared_interests"], ["Coding"])
            self.assertEqual(m1["partner"]["department"], "EEE")

    def test_block_ends_chat_and_prevents_rematch(self) -> None:
        t1, _ = self._create_user()
        t2, p2 = self._create_user()

        with self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t1}
        ) as ws1, self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t2}
        ) as ws2:
            self.assertEqual(ws1.receive_json()["event"], "connection_status")
            self.assertEqual(ws2.receive_json()["event"], "connection_status")

            ws1.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "queue_joined")

            ws2.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "matched")
            self.assertEqual(ws2.receive_json()["event"], "matched")

            block_res = self.client.post(
                "/api/block",
                json={"blocked_session_id": p2["session_id"]},
                cookies={"mecognito_guest": t1},
            )
            self.assertEqual(block_res.status_code, 200)
            self.assertEqual(ws1.receive_json()["event"], "chat_ended")
            left = ws2.receive_json()
            self.assertEqual(left["event"], "partner_left")
            self.assertEqual(left["reason"], "blocked")

            ws1.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "queue_joined")
            ws2.send_json({"event": "join_queue"})
            self.assertEqual(ws2.receive_json()["event"], "queue_joined")

    def test_message_rate_limit(self) -> None:
        t1, _ = self._create_user()
        t2, _ = self._create_user()

        with self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t1}
        ) as ws1, self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t2}
        ) as ws2:
            ws1.receive_json()
            ws2.receive_json()
            ws1.send_json({"event": "join_queue"})
            ws1.receive_json()
            ws2.send_json({"event": "join_queue"})
            ws1.receive_json()
            ws2.receive_json()

            for i in range(10):
                ws1.send_json({"event": "send_message", "content": f"msg {i}"})
                self.assertEqual(ws2.receive_json()["event"], "message")

            ws1.send_json({"event": "send_message", "content": "msg 10"})
            err = ws1.receive_json()
            self.assertEqual(err["event"], "error")
            self.assertIn("too quickly", err["message"].lower())

    def test_stats_active_users_and_polls_voting(self) -> None:
        self.assertEqual(len(POLLS), 40)

        t1, _ = self._create_user()
        t2, _ = self._create_user()

        stats_res = self.client.get("/api/stats")
        self.assertEqual(stats_res.status_code, 200)
        self.assertEqual(stats_res.json()["active_users"], 2)

        poll_res = self.client.get(
            "/api/polls/random", headers={"Authorization": f"Bearer {t1}"}
        )
        self.assertEqual(poll_res.status_code, 200)
        poll = poll_res.json()
        poll_id = poll["id"]
        self.assertIn(poll_id, {p.id for p in POLLS})

        next_poll_res = self.client.get(
            f"/api/polls/random?exclude_id={poll_id}",
            headers={"Authorization": f"Bearer {t1}"},
        )
        self.assertEqual(next_poll_res.status_code, 200)
        self.assertNotEqual(next_poll_res.json()["id"], poll_id)

        vote1 = self.client.post(
            f"/api/polls/{poll_id}/vote",
            json={"choice": "A"},
            headers={"Authorization": f"Bearer {t1}"},
        )
        self.assertEqual(vote1.status_code, 200)
        self.assertEqual(vote1.json()["votes_a"], 1)
        self.assertEqual(vote1.json()["votes_b"], 0)
        self.assertEqual(vote1.json()["user_choice"], "A")

        vote2 = self.client.post(
            f"/api/polls/{poll_id}/vote",
            json={"choice": "B"},
            headers={"Authorization": f"Bearer {t2}"},
        )
        self.assertEqual(vote2.status_code, 200)
        self.assertEqual(vote2.json()["votes_a"], 1)
        self.assertEqual(vote2.json()["votes_b"], 1)
        self.assertEqual(vote2.json()["total_votes"], 2)

        # Updating same session's vote replaces previous vote cleanly
        vote1_change = self.client.post(
            f"/api/polls/{poll_id}/vote",
            json={"choice": "B"},
            headers={"Authorization": f"Bearer {t1}"},
        )
        self.assertEqual(vote1_change.status_code, 200)
        self.assertEqual(vote1_change.json()["votes_a"], 0)
        self.assertEqual(vote1_change.json()["votes_b"], 2)
        self.assertEqual(vote1_change.json()["total_votes"], 2)
        self.assertEqual(vote1_change.json()["user_choice"], "B")

    def test_profanity_filter_censors_entire_message_without_false_positives(self) -> None:
        t1, p1 = self._create_user()
        t2, _ = self._create_user()

        with self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t1}
        ) as ws1, self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t2}
        ) as ws2:
            ws1.receive_json()
            ws2.receive_json()
            ws1.send_json({"event": "join_queue"})
            ws1.receive_json()
            ws2.send_json({"event": "join_queue"})
            m1 = ws1.receive_json()
            ws2.receive_json()
            conv_id = m1["conversation_id"]

            for bad in [
                "Shala ki obostha",
                "তুই একটা হারামি",
                "শুয়োরের বাচ্চা",
                "what the hell bro",
                "Fuck off now",
                "বাল",
            ]:
                ws1.send_json({"event": "send_message", "content": bad})
                relayed = ws2.receive_json()
                self.assertEqual(relayed["event"], "message")
                self.assertEqual(relayed["content"], "****")

            for clean in ["Hello stranger", "Let us play football", "বালতি আর বালিশ"]:
                ws1.send_json({"event": "send_message", "content": clean})
                relayed = ws2.receive_json()
                self.assertEqual(relayed["event"], "message")
                self.assertEqual(relayed["content"], clean)

        hist = self.client.get(
            f"/api/conversations/{conv_id}/messages",
            headers={"Authorization": f"Bearer {t1}"},
        )
        self.assertEqual(hist.status_code, 200)
        hist_items = hist.json()
        contents = [m["content"] for m in hist_items]
        self.assertEqual(contents[:6], ["****"] * 6)
        self.assertEqual(contents[6:], ["Hello stranger", "Let us play football", "বালতি আর বালিশ"])
        self.assertEqual(p1["session_id"], hist_items[0]["sender_session_id"])

    def test_shared_poll_appears_for_both_participants_after_threshold(self) -> None:
        t1, _ = self._create_user()
        t2, _ = self._create_user()

        with self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t1}
        ) as ws1, self.client.websocket_connect(
            "/ws/chat", cookies={"mecognito_guest": t2}
        ) as ws2:
            ws1.receive_json()
            ws2.receive_json()
            ws1.send_json({"event": "join_queue"})
            ws1.receive_json()
            ws2.send_json({"event": "join_queue"})
            m1 = ws1.receive_json()
            ws2.receive_json()
            conv_id = m1["conversation_id"]

            # Force deterministic threshold of 3 messages (10..40 in production)
            matchmaking_manager._conv_state[conv_id].next_poll_at = 3

            for idx in range(3):
                ws1.send_json({"event": "send_message", "content": f"hi {idx}"})
                msg = ws2.receive_json()
                self.assertEqual(msg["event"], "message")

            poll_evt_1 = ws1.receive_json()
            poll_evt_2 = ws2.receive_json()
            self.assertEqual(poll_evt_1["event"], "poll")
            self.assertEqual(poll_evt_2["event"], "poll")
            self.assertEqual(poll_evt_1["id"], poll_evt_2["id"])
            self.assertEqual(poll_evt_1["poll"]["id"], poll_evt_2["poll"]["id"])

            vote_res = self.client.post(
                f"/api/polls/{poll_evt_1['poll']['id']}/vote",
                json={"choice": "A"},
                headers={"Authorization": f"Bearer {t1}"},
            )
            self.assertEqual(vote_res.status_code, 200)

            upd_evt_2 = ws2.receive_json()
            self.assertEqual(upd_evt_2["event"], "poll_update")
            self.assertEqual(upd_evt_2["poll_id"], poll_evt_1["poll"]["id"])
            self.assertEqual(upd_evt_2["votes_a"], 1)
            self.assertEqual(upd_evt_2["total_votes"], 1)

    def test_chatbot_defaults_and_fallback_replies_7_to_15_then_leaves(self) -> None:
        self.assertEqual(chatbot_service.BOT_WAIT_TIMEOUT_SECONDS, 30.0)
        self.assertEqual(chatbot_service.BOT_MIN_REPLIES, 7)
        self.assertEqual(chatbot_service.BOT_MAX_REPLIES, 15)

        t1, _ = self._create_user(interests=["Coding", "Campus Life"])

        with (
            patch.object(chatbot_service, "BOT_WAIT_TIMEOUT_SECONDS", 0.08),
            patch.object(chatbot_service, "BOT_OPENER_DELAY_SECONDS", 1.0),
            patch.object(chatbot_service, "BOT_TYPING_MIN_SECONDS", 0.0),
            patch.object(chatbot_service, "BOT_TYPING_MAX_SECONDS", 0.0),
            patch.object(chatbot_service, "BOT_FAREWELL_LEAVE_DELAY_SECONDS", 0.02),
            patch("app.services.matchmaking_service.POLL_MIN_MESSAGES", 100),
            patch("app.services.matchmaking_service.POLL_MAX_MESSAGES", 100),
            patch("app.services.matchmaking_service.RATE_LIMIT_MAX_MESSAGES", 50),
        ):
            with self.client.websocket_connect(
                "/ws/chat", cookies={"mecognito_guest": t1}
            ) as ws1:
                ws1.receive_json()  # connection_status
                ws1.send_json({"event": "join_queue"})
                queued = ws1.receive_json()
                self.assertEqual(queued["event"], "queue_joined")

                matched = ws1.receive_json()
                self.assertEqual(matched["event"], "matched")
                conv_id = matched["conversation_id"]
                partner = matched["partner"]
                self.assertTrue(partner["session_id"].startswith("bot_"))

                target = matchmaking_manager._bot_sessions[conv_id].bot_chat.target_replies
                self.assertGreaterEqual(target, 7)
                self.assertLessEqual(target, 15)

                prompts = [
                    "hi ki obostha?",
                    "tumi kon dept?",
                    "kacchi naki fuchka?",
                    "coding koro?",
                    "are you a bot?",
                    "what is your name?",
                    "hostel e thako?",
                    "class kemon chole?",
                    "bored lagtese bhai",
                    "ki gaan shuno?",
                    "exam kobe?",
                    "tea naki coffee?",
                    "semester sesh hobe kobe?",
                    "accha tai naki?",
                    "hmm bujhlam",
                ]

                bot_replies: list[str] = []
                partner_left_event: dict | None = None

                for idx in range(target):
                    ws1.send_json({"event": "send_message", "content": prompts[idx]})
                    while True:
                        evt = ws1.receive_json()
                        if evt["event"] == "typing":
                            continue
                        if evt["event"] == "message":
                            bot_replies.append(evt["content"])
                            break
                        if evt["event"] == "partner_left":
                            partner_left_event = evt
                            break
                        if evt["event"] == "error":
                            self.fail(f"Unexpected WebSocket error: {evt}")

                self.assertEqual(len(bot_replies), target)
                if partner_left_event is None:
                    while True:
                        evt = ws1.receive_json()
                        if evt["event"] == "partner_left":
                            partner_left_event = evt
                            break
                        if evt["event"] == "error":
                            self.fail(f"Unexpected WebSocket error: {evt}")

                self.assertIsNotNone(partner_left_event)
                assert partner_left_event is not None
                self.assertEqual(partner_left_event["conversation_id"], conv_id)
                self.assertEqual(partner_left_event["reason"], "disconnected")

                # Verify conversation & messages persisted cleanly in DB
                with get_db_session() as db:
                    conv_row = db.get(ConversationModel, conv_id)
                    self.assertIsNotNone(conv_row)
                    assert conv_row is not None
                    self.assertIsNotNone(conv_row.ended_at)
                    msg_count = (
                        db.query(MessageModel)
                        .filter(MessageModel.conversation_id == conv_id)
                        .count()
                    )
                    self.assertEqual(msg_count, target * 2)

    def test_real_match_cancels_bot_wait_timer(self) -> None:
        t1, p1 = self._create_user(interests=["Music"])
        t2, p2 = self._create_user(interests=["Music"])

        with patch.object(chatbot_service, "BOT_WAIT_TIMEOUT_SECONDS", 0.25):
            with self.client.websocket_connect(
                "/ws/chat", cookies={"mecognito_guest": t1}
            ) as ws1, self.client.websocket_connect(
                "/ws/chat", cookies={"mecognito_guest": t2}
            ) as ws2:
                ws1.receive_json()
                ws2.receive_json()
                ws1.send_json({"event": "join_queue"})
                ws1.receive_json()
                ws2.send_json({"event": "join_queue"})

                m1 = ws1.receive_json()
                m2 = ws2.receive_json()
                self.assertEqual(m1["partner"]["session_id"], p2["session_id"])
                self.assertEqual(m2["partner"]["session_id"], p1["session_id"])
                self.assertEqual(len(matchmaking_manager._queue_timers), 0)
                self.assertEqual(len(matchmaking_manager._bot_sessions), 0)


if __name__ == "__main__":
    unittest.main()
