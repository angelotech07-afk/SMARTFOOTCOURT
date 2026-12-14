from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_student
from app.database.session import get_db
from app.models.order import Order
from app.models.user import User
from app.schemas.order import (
    OrderOut,
    PaymentFailRequest,
    PaymentInitiateRequest,
    PaymentInitiateResponse,
    PaymentVerifyRequest,
)
from app.services.inventory_service import get_inventory_alerts_summary
from app.services.order_service import serialize_order
from app.services.payment_service import (
    initiate_payment_for_order,
    record_payment_failure,
    verify_and_confirm_payment,
)
from app.services.pickup_service import get_display_board_state
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.post("/initiate", response_model=PaymentInitiateResponse)
def initiate_payment(
    payload: PaymentInitiateRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    data = initiate_payment_for_order(db, order, current_user.id, payload.idempotency_key)
    return PaymentInitiateResponse(**data)


@router.post("/verify", response_model=OrderOut)
async def verify_payment(
    payload: PaymentVerifyRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    confirmed_order = verify_and_confirm_payment(
        db=db,
        order=order,
        student_id=current_user.id,
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
        simulate_outcome=payload.simulate_outcome,
    )
    serialized = serialize_order(confirmed_order)
    await ws_manager.notify_order_event(confirmed_order.student_id, "order_confirmed", serialized)
    await ws_manager.broadcast_display_board(get_display_board_state(db))
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return serialized


@router.post("/fail", response_model=OrderOut)
async def fail_payment(
    payload: PaymentFailRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    updated = record_payment_failure(
        db=db,
        order=order,
        student_id=current_user.id,
        razorpay_order_id=payload.razorpay_order_id,
        reason=payload.reason,
    )
    serialized = serialize_order(updated)
    await ws_manager.send_to_student(updated.student_id, {"event": "payment_failed", "order": serialized})
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return serialized
