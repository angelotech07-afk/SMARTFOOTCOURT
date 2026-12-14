from typing import Any, Dict, Set
from fastapi import WebSocket


class OrderWebSocketManager:
    """Manages real-time WebSocket connections for students, staff, and admins."""

    def __init__(self) -> None:
        self.student_connections: Dict[int, Set[WebSocket]] = {}
        self.staff_connections: Set[WebSocket] = set()
        self.display_connections: Set[WebSocket] = set()
        self.inventory_connections: Set[WebSocket] = set()

    async def connect_student(self, student_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.student_connections.setdefault(student_id, set()).add(websocket)

    def disconnect_student(self, student_id: int, websocket: WebSocket) -> None:
        conns = self.student_connections.get(student_id)
        if conns:
            conns.discard(websocket)
            if not conns:
                self.student_connections.pop(student_id, None)

    async def connect_staff(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.staff_connections.add(websocket)

    def disconnect_staff(self, websocket: WebSocket) -> None:
        self.staff_connections.discard(websocket)

    async def connect_display(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.display_connections.add(websocket)

    def disconnect_display(self, websocket: WebSocket) -> None:
        self.display_connections.discard(websocket)

    async def connect_inventory(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.inventory_connections.add(websocket)

    def disconnect_inventory(self, websocket: WebSocket) -> None:
        self.inventory_connections.discard(websocket)

    async def broadcast_display_board(self, board_data: Dict[str, Any]) -> None:
        payload = {"event": "display_board_updated", "board": board_data}
        for ws in list(self.display_connections):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect_display(ws)
        for ws in list(self.staff_connections):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect_staff(ws)

    async def send_to_student(self, student_id: int, payload: Dict[str, Any]) -> None:
        conns = list(self.student_connections.get(student_id, set()))
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect_student(student_id, ws)

    async def broadcast_to_staff(self, payload: Dict[str, Any]) -> None:
        conns = list(self.staff_connections)
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect_staff(ws)

    async def notify_order_event(self, student_id: int, event_type: str, order_data: Dict[str, Any]) -> None:
        message = {
            "event": event_type,
            "order": order_data,
        }
        await self.send_to_student(student_id, message)
        await self.broadcast_to_staff(message)

    async def notify_complaint_event(
        self,
        student_id: int,
        event_type: str,
        complaint_data: Dict[str, Any],
        summary_text: str,
    ) -> None:
        message = {
            "event": event_type,
            "complaint": complaint_data,
            "summary": summary_text,
        }
        await self.send_to_student(student_id, message)
        await self.broadcast_to_staff(message)

    async def broadcast_inventory_event(self, event_type: str, alerts_summary: Dict[str, Any]) -> None:
        payload = {"event": event_type, "alerts": alerts_summary}
        for ws in list(self.inventory_connections):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect_inventory(ws)


ws_manager = OrderWebSocketManager()
