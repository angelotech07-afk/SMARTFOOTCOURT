from datetime import datetime, timezone
import threading
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.enums import (
    COLLECTABLE_ORDER_STATUSES,
    COLLECTED_ORDER_STATUSES,
    OrderStatus,
    PackingStatus,
    PaymentStatus,
)
from app.models.order import Order, OrderItem, OrderStatusHistory, PickupLaneConfig
from app.models.user import User
from app.services.inventory_service import lock_order_row
from app.services.qr_service import verify_qr_or_token

# Process-level synchronization for SQLite concurrency + atomic SQL checks
_TOKEN_ALLOC_LOCK = threading.Lock()
_HANDOVER_LOCK = threading.Lock()

LANE_CODES = ("A", "B", "C", "D")


def infer_storage_temp(item_name: str, category_name: Optional[str] = None) -> str:
    """Classify food item storage temperature cue for pre-packing checklist."""
    name_low = (item_name or "").lower()
    cat_low = (category_name or "").lower()

    if any(k in name_low for k in ("ice cream", "sundae", "falooda")):
        return "FROZEN"
    if any(
        k in cat_low
        for k in ("fresh juices", "milkshakes", "cold drinks")
    ) or any(k in name_low for k in ("shake", "cold coffee", "juice", "soda", "cola", "sprite", "fanta", "buttermilk", "water")):
        return "COLD"
    if any(k in cat_low for k in ("mixtures", "biscuits")) or any(
        k in name_low for k in ("cake", "brownie", "cookie", "biscuit", "chips", "mixture", "murukku", "boondi", "thattai", "pakoda", "peanuts")
    ):
        return "AMBIENT"
    return "HOT"


def ensure_default_lanes(db: Session) -> List[PickupLaneConfig]:
    """Idempotently ensure Racks A, B, C, and D exist in pickup_lane_configs."""
    existing = {
        row.lane_code: row
        for row in db.query(PickupLaneConfig).order_by(PickupLaneConfig.lane_code.asc()).all()
    }
    created_any = False
    for code in LANE_CODES:
        if code not in existing:
            lane = PickupLaneConfig(
                lane_code=code,
                display_name=f"Rack {code}",
                is_active=True,
                capacity_weight=1,
                next_sequence_number=1,
                rack_count=6,
            )
            db.add(lane)
            existing[code] = lane
            created_any = True
    if created_any:
        db.flush()
    return [existing[c] for c in LANE_CODES]


def assign_pickup_token_to_order(db: Session, order: Order) -> Tuple[str, str]:
    """Atomically allocate a unique balanced pickup token & Rack (A1, B1, C1, D1, ...)."""
    if order.pickup_token and order.pickup_lane:
        if not order.pickup_rack:
            order.pickup_rack = f"Rack {order.pickup_lane}"
        return order.pickup_token, order.pickup_lane

    with _TOKEN_ALLOC_LOCK:
        # Refresh in case concurrent caller already assigned it
        db.refresh(order)
        if order.pickup_token and order.pickup_lane:
            if not order.pickup_rack:
                order.pickup_rack = f"Rack {order.pickup_lane}"
            return order.pickup_token, order.pickup_lane

        ensure_default_lanes(db)

        dialect = db.bind.dialect.name if db.bind else "sqlite"
        q = db.query(PickupLaneConfig).order_by(PickupLaneConfig.lane_code.asc())
        if dialect == "postgresql":
            q = q.with_for_update()
        lanes = q.all()

        active_lanes = [l for l in lanes if l.is_active]
        if not active_lanes:
            # Safety fallback: re-enable Rack A if admin disabled every rack
            lanes[0].is_active = True
            active_lanes = [lanes[0]]

        # Balanced allocation weighted by capacity_weight:
        # When capacity_weight == 1 across all active racks -> exact round-robin A1, B1, C1, D1, A2...
        chosen_lane = min(
            active_lanes,
            key=lambda l: ((l.next_sequence_number - 1) / max(1, l.capacity_weight), l.lane_code),
        )

        seq = chosen_lane.next_sequence_number
        candidate = f"{chosen_lane.lane_code}{seq}"
        while db.query(Order.id).filter(Order.pickup_token == candidate).first() is not None:
            seq += 1
            candidate = f"{chosen_lane.lane_code}{seq}"

        chosen_lane.next_sequence_number = seq + 1
        order.pickup_token = candidate
        order.pickup_lane = chosen_lane.lane_code
        order.pickup_rack = f"Rack {chosen_lane.lane_code}"
        db.flush()
        return candidate, chosen_lane.lane_code


def suggest_rack_for_lane(db: Session, lane_code: str) -> str:
    """Suggest the lowest free pickup rack in a lane (e.g., A-R1, A-R2...)."""
    lane = db.get(PickupLaneConfig, lane_code)
    rack_count = lane.rack_count if lane else 6

    occupied = {
        r[0]
        for r in db.query(Order.pickup_rack)
        .filter(
            Order.pickup_lane == lane_code,
            Order.status == OrderStatus.READY,
            Order.pickup_rack.isnot(None),
        )
        .all()
    }
    for idx in range(1, rack_count + 1):
        code = f"{lane_code}-R{idx}"
        if code not in occupied:
            return code

    # Overflow if all primary racks currently hold uncollected packages
    active_ready_cnt = len(occupied)
    return f"{lane_code}-R{(active_ready_cnt % rack_count) + 1}"


def update_order_item_checklist(
    db: Session,
    order: Order,
    item_id: int,
    is_prepared: Optional[bool] = None,
    is_packed: Optional[bool] = None,
) -> Order:
    if order.status in (OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED, OrderStatus.COMPLETED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot modify packing checklist when order is '{order.status.value}'.",
        )

    target_item = next((it for it in order.items if it.id == item_id), None)
    if not target_item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order item not found.")

    if is_prepared is not None:
        target_item.is_prepared = is_prepared
        if not is_prepared:
            target_item.is_packed = False
    if is_packed is not None:
        target_item.is_packed = is_packed
        if is_packed:
            target_item.is_prepared = True

    all_packed = bool(order.items) and all(it.is_prepared and it.is_packed for it in order.items)
    any_done = any(it.is_prepared or it.is_packed for it in order.items)
    if all_packed:
        order.packing_status = PackingStatus.PACKED
    elif any_done:
        order.packing_status = PackingStatus.IN_PROGRESS
    else:
        order.packing_status = PackingStatus.PENDING

    if all(it.is_prepared for it in order.items) and order.prepared_at is None:
        order.prepared_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(order)
    return order


def pack_order_and_mark_ready(
    db: Session,
    order: Order,
    staff_user: User,
    pickup_rack: Optional[str] = None,
    mark_all_items_verified: bool = False,
    note: Optional[str] = None,
) -> Order:
    if order.status in (OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unpaid or cancelled orders cannot be packed or marked Ready.",
        )
    if order.status == OrderStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Completed orders cannot be repacked.",
        )

    if mark_all_items_verified:
        for it in order.items:
            it.is_prepared = True
            it.is_packed = True
    else:
        unverified = [
            it.item_name_snapshot
            for it in order.items
            if not (it.is_prepared and it.is_packed)
        ]
        if unverified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Cannot mark order Ready for Pickup until every item is prepared and packed. "
                    f"Pending items: {', '.join(unverified)}"
                ),
            )

    if not order.pickup_token or not order.pickup_lane:
        assign_pickup_token_to_order(db, order)

    rack = (pickup_rack or "").strip().upper() or order.pickup_rack or suggest_rack_for_lane(db, order.pickup_lane)
    now = datetime.now(timezone.utc)
    prev_status = order.status.value

    order.packing_status = PackingStatus.PACKED
    if order.prepared_at is None:
        order.prepared_at = now
    order.packed_at = now
    order.packed_by_staff_id = staff_user.id
    order.pickup_rack = rack
    order.status = OrderStatus.READY

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=prev_status,
            to_status=OrderStatus.READY.value,
            changed_by_user_id=staff_user.id,
            note=note or f"Packed & placed at Rack {rack} (Token {order.pickup_token}) by {staff_user.full_name}",
        )
    )
    db.commit()
    db.refresh(order)
    return order


def lookup_order_by_token_or_qr(
    db: Session,
    query_str: Optional[str] = None,
    qr_payload: Optional[str] = None,
    token_code: Optional[str] = None,
) -> Tuple[bool, str, Optional[Order], str]:
    """Lookup & validate an order using pickup token (A1), order number, or QR payload/TK code."""
    if qr_payload or token_code:
        valid, msg, order, _qr = verify_qr_or_token(db, qr_payload=qr_payload, token_code=token_code)
        return valid, msg, order, "QR"

    raw = (query_str or "").strip().upper()
    if not raw:
        return False, "Enter a pickup token (e.g. A1), order number, or scan a QR code.", None, "TOKEN"

    if raw.startswith("TK-") or raw.startswith("{"):
        valid, msg, order, _qr = verify_qr_or_token(
            db,
            qr_payload=query_str if raw.startswith("{") else None,
            token_code=raw if raw.startswith("TK-") else None,
        )
        return valid, msg, order, "QR"

    order = (
        db.query(Order)
        .filter((Order.pickup_token == raw) | (Order.order_number == raw))
        .first()
    )
    if not order:
        return False, f"No order found matching token or reference '{raw}'.", None, "TOKEN"

    has_paid = any(p.status == PaymentStatus.SUCCESSFUL for p in order.payments)
    if not has_paid or order.status == OrderStatus.AWAITING_PAYMENT:
        return False, f"Order {order.order_number} is unpaid and cannot be collected.", order, "TOKEN"

    if order.status == OrderStatus.CANCELLED:
        return False, f"Order {order.order_number} was cancelled.", order, "TOKEN"

    if order.status == OrderStatus.CANCELLATION_PENDING:
        return False, f"Order {order.order_number} cancellation and refund are currently in progress.", order, "TOKEN"

    if order.status in COLLECTED_ORDER_STATUSES or order.collected_at is not None:
        return (
            False,
            "This order has already been collected. QR token expired.",
            order,
            "TOKEN",
        )

    if order.status not in COLLECTABLE_ORDER_STATUSES:
        return (
            False,
            f"Order {order.order_number} is currently '{order.status.value}' and cannot be collected.",
            order,
            "TOKEN",
        )

    rack_label = order.pickup_rack or (f"Rack {order.pickup_lane}" if order.pickup_lane else "Counter")
    return True, f"Pickup Token {order.pickup_token or order.order_number} verified! Collect from {rack_label}.", order, "TOKEN"


def _execute_atomic_collection_update(
    db: Session,
    target_order: Order,
    actor_user: User,
    source: str,
    method: str,
    note: str,
    target_status: OrderStatus = OrderStatus.COLLECTED,
    allowed_statuses: Tuple[OrderStatus, ...] = COLLECTABLE_ORDER_STATUSES,
) -> Order:
    """Atomically transition an uncollected order once, blocking concurrent confirmations."""
    now = datetime.now(timezone.utc)
    prev_status = target_order.status.value
    allowed_values = [s.value for s in allowed_statuses]
    placeholders = ", ".join(f":st_{i}" for i in range(len(allowed_values)))
    params = {
        "collected": target_status.value,
        "now": now,
        "actor_id": actor_user.id,
        "source": source,
        "method": method,
        "oid": target_order.id,
        **{f"st_{i}": val for i, val in enumerate(allowed_values)},
    }
    res = db.execute(
        text(
            "UPDATE orders SET status = :collected, collected_at = :now, completed_at = :now, "
            "collected_by = :actor_id, collection_confirmed_by = :actor_id, "
            "collection_confirmation_source = :source, collection_method = :method, updated_at = :now "
            f"WHERE id = :oid AND collected_at IS NULL AND status IN ({placeholders})"
        ),
        params,
    )
    if res.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Collection conflict: this order was already confirmed as collected.",
        )

    if target_order.qr_token:
        target_order.qr_token.is_used = True
        if target_order.qr_token.used_at is None:
            target_order.qr_token.used_at = now
        target_order.qr_token.expires_at = now
        if source == "STAFF":
            target_order.qr_token.verified_by_staff_id = actor_user.id

    db.add(
        OrderStatusHistory(
            order_id=target_order.id,
            from_status=prev_status,
            to_status=target_status.value,
            changed_by_user_id=actor_user.id,
            note=note,
        )
    )
    db.commit()
    db.expire_all()
    return db.get(Order, target_order.id)


def confirm_physical_handover(
    db: Session,
    staff_user: User,
    order_id: Optional[int] = None,
    pickup_token: Optional[str] = None,
    qr_payload: Optional[str] = None,
    token_code: Optional[str] = None,
    collection_method: str = "TOKEN",
) -> Order:
    """Atomically mark a paid order as Collected upon explicit staff handover confirmation."""
    with _HANDOVER_LOCK:
        target_order: Optional[Order] = None
        if order_id is not None:
            target_order = db.get(Order, order_id)
        elif qr_payload or token_code:
            valid, msg, order, _qr = verify_qr_or_token(db, qr_payload=qr_payload, token_code=token_code)
            if not valid or not order:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
            target_order = order
            collection_method = "QR"
        elif pickup_token:
            valid, msg, order, detected_method = lookup_order_by_token_or_qr(db, query_str=pickup_token)
            if not valid or not order:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
            target_order = order
            collection_method = detected_method

        if not target_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found for handover.")

        target_order = lock_order_row(db, target_order.id)
        if not target_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found for handover.")

        has_paid = any(p.status == PaymentStatus.SUCCESSFUL for p in target_order.payments)
        if not has_paid or target_order.status == OrderStatus.AWAITING_PAYMENT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unpaid order cannot be collected.",
            )
        if target_order.status == OrderStatus.CANCELLATION_PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order cancellation and refund are in progress and cannot be collected.",
            )
        if target_order.status == OrderStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cancelled order cannot be collected.",
            )
        if target_order.status in COLLECTED_ORDER_STATUSES or target_order.collected_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate collection blocked: Order {target_order.pickup_token or target_order.order_number} was already collected.",
            )
        if target_order.status not in COLLECTABLE_ORDER_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Order cannot be collected in status '{target_order.status.value}'.",
            )

        rack_label = target_order.pickup_rack or (f"Rack {target_order.pickup_lane}" if target_order.pickup_lane else "Counter")
        note = (
            f"Handover confirmed via {collection_method} "
            f"(Token {target_order.pickup_token or '-'}, {rack_label}) "
            f"by {staff_user.full_name}"
        )
        return _execute_atomic_collection_update(
            db,
            target_order=target_order,
            actor_user=staff_user,
            source="STAFF",
            method=collection_method,
            note=note,
        )


def confirm_student_collection(
    db: Session,
    student_user: User,
    order_id: int,
) -> Order:
    """Allow an authenticated student to mark their own Ready order as Completed once."""
    with _HANDOVER_LOCK:
        target_order = lock_order_row(db, order_id)
        if not target_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

        if target_order.student_id != student_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only confirm collection of your own order.",
            )

        if target_order.status in COLLECTED_ORDER_STATUSES or target_order.collected_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This order has already been collected. QR token expired.",
            )

        if target_order.status == OrderStatus.CANCELLATION_PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order cancellation and refund are in progress and cannot be marked as collected.",
            )

        if target_order.status == OrderStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cancelled order cannot be marked as collected.",
            )

        has_paid = any(p.status == PaymentStatus.SUCCESSFUL for p in target_order.payments)
        if not has_paid or target_order.status == OrderStatus.AWAITING_PAYMENT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only successfully paid orders can be marked as collected.",
            )

        if target_order.status not in COLLECTABLE_ORDER_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Order cannot be marked as collected in status '{target_order.status.value}'.",
            )

        note = f"Student {student_user.full_name} confirmed food collection."
        return _execute_atomic_collection_update(
            db,
            target_order=target_order,
            actor_user=student_user,
            source="STUDENT",
            method="STUDENT_APP",
            note=note,
            target_status=OrderStatus.COMPLETED,
            allowed_statuses=COLLECTABLE_ORDER_STATUSES,
        )


def get_display_board_state(db: Session) -> Dict[str, dict]:
    """Return privacy-safe public display board state per Rack A-D (NO student PII)."""
    lanes = ensure_default_lanes(db)
    active_orders = (
        db.query(Order)
        .filter(
            Order.is_sample_data.is_(False),
            Order.status.in_(COLLECTABLE_ORDER_STATUSES),
            Order.pickup_token.isnot(None),
        )
        .order_by(Order.confirmed_at.asc(), Order.id.asc())
        .all()
    )

    by_lane: Dict[str, dict] = {
        l.lane_code: {
            "lane_code": l.lane_code,
            "display_name": f"Rack {l.lane_code}",
            "is_active": l.is_active,
            "ready_tokens": [],
            "preparing_tokens": [],
        }
        for l in lanes
    }
    for o in active_orders:
        if o.pickup_lane in by_lane:
            by_lane[o.pickup_lane]["ready_tokens"].append(
                {
                    "pickup_token": o.pickup_token,
                    "pickup_rack": o.pickup_rack or f"Rack {o.pickup_lane}",
                    "order_number": o.order_number,
                    "status": o.status.value,
                    "confirmed_at": o.confirmed_at.isoformat() if o.confirmed_at else None,
                }
            )

    return {"lanes": [by_lane[c] for c in LANE_CODES], "updated_at": datetime.now(timezone.utc).isoformat()}
