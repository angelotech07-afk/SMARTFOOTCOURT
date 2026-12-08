from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_student
from app.database.session import get_db
from app.models.enums import COLLECTABLE_ORDER_STATUSES, OrderStatus, UserRole
from app.models.order import Order, OrderStatusHistory, Payment
from app.models.user import User
from app.schemas.order import OrderCreateRequest, OrderOut, PaymentOut
from app.services.order_service import create_order_from_cart, serialize_order
from app.services.pickup_service import confirm_student_collection, get_display_board_state
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/orders", tags=["Student Orders"])

ACTIVE_STUDENT_STATUSES = list(COLLECTABLE_ORDER_STATUSES)


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = create_order_from_cart(db, current_user, payload.items, payload.notes)
    return serialize_order(order)


@router.get("/my/active", response_model=List[OrderOut])
def my_active_orders(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .filter(
            Order.student_id == current_user.id,
            Order.is_sample_data.is_(False),
            Order.status.in_(ACTIVE_STUDENT_STATUSES),
        )
        .order_by(Order.created_at.desc())
        .all()
    )
    return [serialize_order(o) for o in orders]


@router.get("/my", response_model=List[OrderOut])
def my_orders(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .filter(Order.student_id == current_user.id, Order.is_sample_data.is_(False))
        .order_by(Order.created_at.desc())
        .all()
    )
    return [serialize_order(o) for o in orders]


@router.get("/my/payments", response_model=List[PaymentOut])
def my_payments(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    payments = (
        db.query(Payment)
        .join(Order, Payment.order_id == Order.id)
        .filter(Payment.student_id == current_user.id, Order.is_sample_data.is_(False))
        .order_by(Payment.created_at.desc())
        .all()
    )
    return [PaymentOut.model_validate(p) for p in payments]


@router.get("/{order_id}", response_model=OrderOut)
def get_order_detail(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if current_user.role == UserRole.STUDENT and order.student_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return serialize_order(order)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_unpaid_order(
    order_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order or order.student_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status != OrderStatus.AWAITING_PAYMENT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only unpaid orders awaiting payment can be cancelled directly.",
        )
    order.status = OrderStatus.CANCELLED
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=OrderStatus.AWAITING_PAYMENT.value,
            to_status=OrderStatus.CANCELLED.value,
            changed_by_user_id=current_user.id,
            note="Cancelled by student before payment.",
        )
    )
    db.commit()
    db.refresh(order)
    return serialize_order(order)


@router.post("/{order_id}/confirm-collection", response_model=OrderOut)
async def student_confirm_collection(
    order_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    updated = confirm_student_collection(db=db, student_user=current_user, order_id=order_id)
    serialized = serialize_order(updated)
    await ws_manager.notify_order_event(updated.student_id, "order_collected", serialized)
    await ws_manager.broadcast_display_board(get_display_board_state(db))
    return serialized
