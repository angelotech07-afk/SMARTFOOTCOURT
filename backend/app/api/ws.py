from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
import jwt

from app.core.security import decode_access_token
from app.database.session import SessionLocal
from app.models.enums import UserRole
from app.models.user import User
from app.services.pickup_service import get_display_board_state
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["Real-Time WebSockets"])


def _authenticate_ws_token(token: str) -> User | None:
    try:
        payload = decode_access_token(token)
        user_id = int(payload.get("sub", ""))
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user or not user.is_active:
            return None
        return user
    finally:
        db.close()


@router.websocket("/ws/orders/student")
async def student_orders_ws(websocket: WebSocket, token: str = Query(...)):
    user = _authenticate_ws_token(token)
    if not user or user.role != UserRole.STUDENT:
        await websocket.close(code=1008)
        return

    await ws_manager.connect_student(user.id, websocket)
    try:
        await websocket.send_json({"event": "connected", "role": "student", "user_id": user.id})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect_student(user.id, websocket)
    except Exception:
        ws_manager.disconnect_student(user.id, websocket)


@router.websocket("/ws/orders/staff")
async def staff_orders_ws(websocket: WebSocket, token: str = Query(...)):
    user = _authenticate_ws_token(token)
    if not user or user.role not in (UserRole.STAFF, UserRole.ADMIN):
        await websocket.close(code=1008)
        return

    await ws_manager.connect_staff(websocket)
    try:
        await websocket.send_json({"event": "connected", "role": user.role.value, "user_id": user.id})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect_staff(websocket)
    except Exception:
        ws_manager.disconnect_staff(websocket)


@router.websocket("/ws/display")
async def public_display_board_ws(websocket: WebSocket):
    await ws_manager.connect_display(websocket)
    db = SessionLocal()
    try:
        board = get_display_board_state(db)
        await websocket.send_json({"event": "display_board_updated", "board": board})
    finally:
        db.close()

    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect_display(websocket)
    except Exception:
        ws_manager.disconnect_display(websocket)


@router.websocket("/ws/inventory")
async def inventory_alerts_ws(websocket: WebSocket, token: str = Query(...)):
    user = _authenticate_ws_token(token)
    if not user or user.role not in (UserRole.STAFF, UserRole.ADMIN):
        await websocket.close(code=1008)
        return

    await ws_manager.connect_inventory(websocket)
    try:
        await websocket.send_json({"event": "connected", "role": user.role.value, "user_id": user.id})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect_inventory(websocket)
    except Exception:
        ws_manager.disconnect_inventory(websocket)
