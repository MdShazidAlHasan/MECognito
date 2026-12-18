from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.config import settings
from app.services.matchmaking_service import matchmaking_manager
from app.services.session_service import session_store

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket) -> None:
    guest_token = websocket.query_params.get("token") or websocket.cookies.get(
        settings.session_cookie_name
    )
    record = session_store.get_by_token(guest_token)
    if not record:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await matchmaking_manager.connect(record, websocket)

    try:
        while True:
            try:
                payload = await websocket.receive_json()
            except ValueError:
                await websocket.send_json(
                    {"event": "error", "message": "Invalid JSON payload."}
                )
                continue

            if not isinstance(payload, dict):
                await websocket.send_json(
                    {"event": "error", "message": "Payload must be a JSON object."}
                )
                continue

            event = payload.get("event")
            if event == "ping":
                await websocket.send_json({"event": "pong"})
            elif event == "join_queue":
                await matchmaking_manager.join_queue(record.session_id)
            elif event == "leave_queue":
                await matchmaking_manager.leave_queue(record.session_id)
            elif event == "next_stranger":
                await matchmaking_manager.next_stranger(record.session_id)
            elif event == "disconnect_chat":
                await matchmaking_manager.disconnect_chat(record.session_id)
            elif event == "send_message":
                content = payload.get("content")
                if not isinstance(content, str):
                    await websocket.send_json(
                        {"event": "error", "message": "Message content must be a string."}
                    )
                    continue
                await matchmaking_manager.send_message(record.session_id, content)
            elif event == "typing":
                is_typing = bool(payload.get("is_typing", True))
                await matchmaking_manager.relay_typing(record.session_id, is_typing)
            else:
                await websocket.send_json(
                    {"event": "error", "message": f"Unknown event '{event}'."}
                )
    except WebSocketDisconnect:
        pass
    finally:
        await matchmaking_manager.disconnect_socket(record.session_id, websocket)
