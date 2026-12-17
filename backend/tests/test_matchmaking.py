import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.services.matchmaking_service import matchmaking_manager
from app.services.session_service import session_store


class MatchmakingWebSocketTests(unittest.TestCase):
    def setUp(self) -> None:
        session_store._by_token_hash.clear()
        session_store._blocks.clear()
        session_store._reports.clear()
        matchmaking_manager._connections.clear()
        matchmaking_manager._waiting_queue.clear()
        matchmaking_manager._pairs.clear()

    def _create_client(
        self, interests: list[str] | None = None, department: str | None = None
    ) -> tuple[TestClient, dict]:
        client = TestClient(app)
        res = client.post("/api/guest/session")
        self.assertEqual(res.status_code, 201)
        if interests is not None or department is not None:
            patch_res = client.patch(
                "/api/guest/profile",
                json={"interests": interests or [], "department": department},
            )
            self.assertEqual(patch_res.status_code, 200)
            return client, patch_res.json()
        return client, res.json()

    def test_websocket_rejects_unauthenticated_client(self) -> None:
        client = TestClient(app)
        with self.assertRaises(Exception):
            with client.websocket_connect("/ws/chat"):
                pass

    def test_interest_matchmaking_relay_and_disconnect(self) -> None:
        c1, p1 = self._create_client(interests=["Coding", "Music"], department="CSE")
        c2, p2 = self._create_client(interests=["Gaming"])
        c3, p3 = self._create_client(interests=["Coding", "Campus Life"], department="EEE")

        with c1.websocket_connect("/ws/chat") as ws1, c2.websocket_connect(
            "/ws/chat"
        ) as ws2, c3.websocket_connect("/ws/chat") as ws3:
            self.assertEqual(ws1.receive_json()["event"], "connection_status")
            self.assertEqual(ws2.receive_json()["event"], "connection_status")
            self.assertEqual(ws3.receive_json()["event"], "connection_status")

            # c2 and c3 join queue first
            ws2.send_json({"event": "join_queue"})
            self.assertEqual(ws2.receive_json()["event"], "queue_joined")

            # Without forcing an immediate match on c2, wait—c3 joins and would match c2 immediately.
            # Instead test interest preference by having c2 and c3 wait? No, 2 waiters match immediately.
            # So test c1 + c3 matching when c2 is paired or test 2-way match + shared interests!
            ws3.send_json({"event": "join_queue"})
            m2 = ws2.receive_json()
            m3 = ws3.receive_json()
            self.assertEqual(m2["event"], "matched")
            self.assertEqual(m3["event"], "matched")
            self.assertEqual(m2["conversation_id"], m3["conversation_id"])
            self.assertEqual(m2["partner"]["session_id"], p3["session_id"])

            # c2 sends typing & message to c3
            ws2.send_json({"event": "typing", "is_typing": True})
            self.assertEqual(
                ws3.receive_json(), {"event": "typing", "is_typing": True}
            )

            ws2.send_json({"event": "send_message", "content": "Hello from MEC!"})
            relayed = ws3.receive_json()
            self.assertEqual(relayed["event"], "message")
            self.assertEqual(relayed["content"], "Hello from MEC!")
            self.assertEqual(relayed["conversation_id"], m2["conversation_id"])

            # c1 joins queue, c3 clicks next_stranger -> c2 gets partner_left, c3 matches c1 with shared interest
            ws1.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "queue_joined")

            ws3.send_json({"event": "next_stranger"})
            left = ws2.receive_json()
            self.assertEqual(left["event"], "partner_left")
            self.assertEqual(left["reason"], "next")

            m1 = ws1.receive_json()
            m3_new = ws3.receive_json()
            self.assertEqual(m1["event"], "matched")
            self.assertEqual(m3_new["event"], "matched")
            self.assertEqual(m1["partner"]["session_id"], p3["session_id"])
            self.assertEqual(m1["partner"]["shared_interests"], ["Coding"])
            self.assertEqual(m1["partner"]["department"], "EEE")

    def test_block_ends_chat_and_prevents_rematch(self) -> None:
        c1, p1 = self._create_client()
        c2, p2 = self._create_client()

        with c1.websocket_connect("/ws/chat") as ws1, c2.websocket_connect(
            "/ws/chat"
        ) as ws2:
            self.assertEqual(ws1.receive_json()["event"], "connection_status")
            self.assertEqual(ws2.receive_json()["event"], "connection_status")

            ws1.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "queue_joined")

            ws2.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "matched")
            self.assertEqual(ws2.receive_json()["event"], "matched")

            # c1 blocks c2 -> both notified and unpaired
            block_res = c1.post(
                "/api/block", json={"blocked_session_id": p2["session_id"]}
            )
            self.assertEqual(block_res.status_code, 200)
            self.assertEqual(ws1.receive_json()["event"], "chat_ended")
            left = ws2.receive_json()
            self.assertEqual(left["event"], "partner_left")
            self.assertEqual(left["reason"], "blocked")

            # Both rejoin queue -> must NOT match each other
            ws1.send_json({"event": "join_queue"})
            self.assertEqual(ws1.receive_json()["event"], "queue_joined")
            ws2.send_json({"event": "join_queue"})
            self.assertEqual(ws2.receive_json()["event"], "queue_joined")

    def test_message_rate_limit(self) -> None:
        c1, _ = self._create_client()
        c2, _ = self._create_client()

        with c1.websocket_connect("/ws/chat") as ws1, c2.websocket_connect(
            "/ws/chat"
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


if __name__ == "__main__":
    unittest.main()
