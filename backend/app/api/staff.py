from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import require_staff
from app.database.session import get_db
from app.models.enums import COLLECTABLE_ORDER_STATUSES, COLLECTED_ORDER_STATUSES, OrderStatus, PaymentStatus
from app.models.order import Order
from app.models.user import User
from app.schemas.order import (
    OrderItemChecklistUpdate,
    OrderOut,
    PackOrderReadyRequest,
    PickupCollectRequest,
    PickupLaneConfigOut,
    QRVerifyRequest,
    QRVerifyResponse,
    StaffStatusUpdateRequest,
)
from app.services.order_service import serialize_order
from app.services.pickup_service import (
    LANE_CODES,
    confirm_physical_handover,
    ensure_default_lanes,
    get_display_board_state,
    lookup_order_by_token_or_qr,
)
from app.services.qr_service import verify_qr_or_token
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api", tags=["Staff Kitchen, QR Handover & Pickup Racks"])


@router.get("/display/board")
def public_display_board(db: Session = Depends(get_db)):
    """Privacy-safe public pickup display board (Rack A-D tokens only; zero student PII)."""
    return get_display_board_state(db)


@router.get("/staff/orders", response_model=List[OrderOut])
def list_paid_orders(
    status_filter: Optional[OrderStatus] = Query(default=None, alias="status"),
    pickup_lane: Optional[str] = Query(default=None, pattern="^[ABCD]$"),
    collection_state: Optional[str] = Query(default=None, pattern="^(all|uncollected|collected)$"),
    include_completed: bool = Query(default=True),
    db: Session = Depends(get_db),
    _staff: User = Depends(require_staff),
):
    """Return paid/active & collected orders for kitchen staff (never unpaid Awaiting Payment orders)."""
    q = db.query(Order).filter(
        Order.status != OrderStatus.AWAITING_PAYMENT,
        Order.status != OrderStatus.CANCELLED,
        Order.is_sample_data.is_(False),
    )
    if status_filter is not None:
        q = q.filter(Order.status == status_filter)
    elif collection_state == "uncollected":
        q = q.filter(Order.status.in_(COLLECTABLE_ORDER_STATUSES))
    elif collection_state == "collected":
        q = q.filter(Order.status.in_(COLLECTED_ORDER_STATUSES))
    elif not include_completed:
        q = q.filter(Order.status.notin_(COLLECTED_ORDER_STATUSES))

    if pickup_lane is not None:
        q = q.filter(Order.pickup_lane == pickup_lane)

    if collection_state == "collected":
        q = q.order_by(Order.collected_at.desc(), Order.id.desc())
    else:
        q = q.order_by(Order.created_at.desc())

    orders = q.limit(300).all()
    return [serialize_order(o) for o in orders]


@router.get("/staff/summary")
def daily_staff_summary(
    db: Session = Depends(get_db),
    _staff: User = Depends(require_staff),
):
    now = datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)

    todays_orders = (
        db.query(Order)
        .filter(Order.created_at >= start_of_day, Order.is_sample_data.is_(False))
        .all()
    )
    paid_today = [
        o for o in todays_orders
        if any(p.status == PaymentStatus.SUCCESSFUL for p in o.payments)
        and o.status != OrderStatus.CANCELLED
    ]

    uncollected_count = sum(1 for o in paid_today if o.status in COLLECTABLE_ORDER_STATUSES)
    collected_count = sum(1 for o in paid_today if o.status in COLLECTED_ORDER_STATUSES)
    today_revenue = sum((Decimal(o.total_amount) for o in paid_today), Decimal("0.00"))

    rack_breakdown = {
        code: {
            "rack": f"Rack {code}",
            "uncollected": sum(1 for o in paid_today if o.pickup_lane == code and o.status in COLLECTABLE_ORDER_STATUSES),
            "collected": sum(1 for o in paid_today if o.pickup_lane == code and o.status in COLLECTED_ORDER_STATUSES),
        }
        for code in LANE_CODES
    }

    return {
        "date": now.date().isoformat(),
        "total_paid_orders_today": len(paid_today),
        "today_revenue": float(today_revenue),
        "uncollected_count": uncollected_count,
        "collected_count": collected_count,
        "rack_breakdown": rack_breakdown,
    }


@router.patch("/staff/orders/{order_id}/status", response_model=OrderOut)
async def update_order_status(
    order_id: int,
    payload: StaffStatusUpdateRequest,
    _staff: User = Depends(require_staff),
):
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Manual kitchen status clicks have been removed. Paid orders arrive automatically and complete upon QR handover.",
    )


@router.patch("/staff/orders/{order_id}/items/{item_id}/checklist", response_model=OrderOut)
async def update_packing_checklist_item(
    order_id: int,
    item_id: int,
    payload: OrderItemChecklistUpdate,
    _staff: User = Depends(require_staff),
):
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Manual packing checklist transitions have been removed in the simplified QR pickup workflow.",
    )


@router.get("/staff/orders/{order_id}/suggested-rack")
def get_suggested_rack(
    order_id: int,
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    lane = order.pickup_lane or "A"
    return {"lane": lane, "suggested_rack": order.pickup_rack or f"Rack {lane}"}


@router.post("/staff/orders/{order_id}/pack-ready", response_model=OrderOut)
async def pack_order_ready(
    order_id: int,
    payload: PackOrderReadyRequest,
    _staff: User = Depends(require_staff),
):
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Manual Ready marking has been removed. Paid orders are collectable immediately at their assigned Rack after staff QR scan.",
    )


@router.get("/staff/pickup/lanes")
def get_pickup_lanes_board(
    db: Session = Depends(get_db),
    _staff: User = Depends(require_staff),
):
    lanes = ensure_default_lanes(db)
    orders = (
        db.query(Order)
        .filter(
            Order.is_sample_data.is_(False),
            Order.status.notin_([OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED]),
            Order.pickup_lane.isnot(None),
        )
        .order_by(Order.confirmed_at.desc(), Order.id.desc())
        .all()
    )

    lane_groups = {
        l.lane_code: {
            "config": PickupLaneConfigOut.model_validate(l).model_dump(mode="json"),
            "ready_orders": [],
            "pending_orders": [],
            "collected_orders": [],
        }
        for l in lanes
    }
    for o in orders:
        grp = lane_groups.get(o.pickup_lane)
        if not grp:
            continue
        ser = serialize_order(o)
        if o.status in COLLECTED_ORDER_STATUSES:
            grp["collected_orders"].append(ser)
        else:
            grp["ready_orders"].append(ser)

    return {"lanes": [lane_groups[c] for c in LANE_CODES]}


@router.get("/staff/pickup/lookup", response_model=QRVerifyResponse)
def lookup_pickup_order(
    query: Optional[str] = Query(default=None),
    qr_payload: Optional[str] = Query(default=None),
    token_code: Optional[str] = Query(default=None),
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    """Look up and validate an order by pickup token (A1), order ref, or QR payload WITHOUT completing it."""
    valid, msg, order, _method = lookup_order_by_token_or_qr(
        db=db,
        query_str=query,
        qr_payload=qr_payload,
        token_code=token_code,
    )
    return QRVerifyResponse(
        valid=valid,
        message=msg,
        order=serialize_order(order) if order else None,
    )


@router.post("/staff/pickup/collect", response_model=QRVerifyResponse)
async def collect_order_handover(
    payload: PickupCollectRequest,
    staff_user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    """Explicit staff confirmation of physical package handover via Token or QR."""
    order = confirm_physical_handover(
        db=db,
        staff_user=staff_user,
        order_id=payload.order_id,
        pickup_token=payload.pickup_token,
        qr_payload=payload.qr_payload,
        token_code=payload.token_code,
        collection_method=payload.collection_method,
    )
    serialized = serialize_order(order)
    await ws_manager.notify_order_event(order.student_id, "order_collected", serialized)
    await ws_manager.broadcast_display_board(get_display_board_state(db))
    return QRVerifyResponse(
        valid=True,
        message=f"Handover confirmed for {order.pickup_token or order.order_number} ({order.collection_method}).",
        order=serialized,
    )


@router.post("/staff/qr/verify", response_model=QRVerifyResponse)
async def verify_qr_code(
    payload: QRVerifyRequest,
    staff_user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    valid, message, order, qr_record = verify_qr_or_token(
        db=db,
        qr_payload=payload.qr_payload,
        token_code=payload.token_code,
    )
    if not valid or not order or not qr_record:
        return QRVerifyResponse(
            valid=False,
            message=message,
            order=serialize_order(order) if order else None,
        )

    if payload.mark_completed:
        try:
            completed = confirm_physical_handover(
                db=db,
                staff_user=staff_user,
                order_id=order.id,
                collection_method="QR",
            )
        except HTTPException as exc:
            return QRVerifyResponse(
                valid=False,
                message=str(exc.detail),
                order=serialize_order(order),
            )
        serialized = serialize_order(completed)
        await ws_manager.notify_order_event(completed.student_id, "order_collected", serialized)
        await ws_manager.broadcast_display_board(get_display_board_state(db))
        return QRVerifyResponse(
            valid=True,
            message=f"Token {qr_record.token_code} verified! Order {completed.order_number} marked as Collected.",
            order=serialized,
        )

    return QRVerifyResponse(
        valid=True,
        message=message,
        order=serialize_order(order),
    )
