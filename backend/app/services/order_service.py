from datetime import datetime, timezone
from decimal import Decimal
import secrets
from typing import Dict, List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.models.menu import FoodItem
from app.models.order import Order, OrderItem, OrderStatusHistory
from app.models.user import User
from app.schemas.order import CartItemInput, OrderOut
from app.services.inventory_service import (
    _INVENTORY_LOCK,
    reserve_stock_for_order_locked,
)
from app.services.pickup_service import infer_storage_temp


def generate_order_number() -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M")
    suffix = secrets.token_hex(2).upper()
    return f"SC-{stamp}-{suffix}"


def create_order_from_cart(
    db: Session,
    student: User,
    items: List[CartItemInput],
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> Order:
    clean_idem = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None

    with _INVENTORY_LOCK:
        # Idempotency check prevents duplicate orders & duplicate stock reservations on client retries
        if clean_idem:
            existing_order = (
                db.query(Order)
                .filter(Order.idempotency_key == clean_idem)
                .first()
            )
            if existing_order:
                if existing_order.student_id != student.id:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Idempotency key belongs to another order.",
                    )
                if existing_order.status == OrderStatus.CANCELLED:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="This order was cancelled. Please start a new order.",
                    )
                return existing_order

        # Aggregate quantities if duplicate food_item_id passed
        qty_by_id: Dict[int, int] = {}
        for entry in items:
            qty_by_id[entry.food_item_id] = qty_by_id.get(entry.food_item_id, 0) + entry.quantity

        food_items = db.query(FoodItem).filter(FoodItem.id.in_(list(qty_by_id.keys()))).all()
        items_map = {fi.id: fi for fi in food_items}

        if len(items_map) != len(qty_by_id):
            missing = set(qty_by_id.keys()) - set(items_map.keys())
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Food item(s) not found: {sorted(missing)}",
            )

        subtotal = Decimal("0.00")
        order_items: List[OrderItem] = []

        for item_id, qty in qty_by_id.items():
            fi = items_map[item_id]
            line_total = (Decimal(fi.price) * Decimal(qty)).quantize(Decimal("0.01"))
            subtotal += line_total
            order_items.append(
                OrderItem(
                    food_item_id=fi.id,
                    item_name_snapshot=fi.name,
                    unit_price=Decimal(fi.price).quantize(Decimal("0.01")),
                    quantity=qty,
                    line_total=line_total,
                    storage_temp=infer_storage_temp(fi.name, fi.category.name if fi.category else None),
                )
            )

        tax_amount = (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))
        total_amount = (subtotal + tax_amount).quantize(Decimal("0.01"))

        order_number = generate_order_number()
        while db.query(Order).filter(Order.order_number == order_number).first() is not None:
            order_number = generate_order_number()

        order = Order(
            order_number=order_number,
            student_id=student.id,
            status=OrderStatus.AWAITING_PAYMENT,
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            notes=notes,
            idempotency_key=clean_idem,
            is_sample_data=False,
            items=order_items,
        )
        db.add(order)
        db.flush()

        # Atomically validate & reserve stock; rolls back completely if any item fails
        reserve_stock_for_order_locked(
            db,
            order=order,
            items_map=items_map,
            qty_by_id=qty_by_id,
            student_user_id=student.id,
        )

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status=OrderStatus.AWAITING_PAYMENT.value,
                changed_by_user_id=student.id,
                note="Order created with atomic stock reservation; awaiting online payment confirmation.",
            )
        )
        db.commit()
        db.refresh(order)
        return order


def serialize_order(order: Order) -> dict:
    student_name = order.student.full_name if order.student else None
    roll = (
        order.student.student_profile.roll_number
        if order.student and order.student.student_profile
        else None
    )
    img_by_item_id = {
        oi.id: (oi.food_item.image_url if oi.food_item else None)
        for oi in order.items
    }
    out = OrderOut.model_validate(order).model_dump(mode="json")
    for oi_out in out.get("items", []):
        oi_out["image_url"] = img_by_item_id.get(oi_out["id"])
    out["student_name"] = student_name
    out["student_roll_number"] = roll
    out["packed_by_staff_name"] = order.packed_by_staff.full_name if order.packed_by_staff else None
    out["collected_by_name"] = order.collected_by_staff.full_name if order.collected_by_staff else None
    out["collection_confirmed_by_name"] = (
        order.collection_confirmed_user.full_name
        if order.collection_confirmed_user
        else (order.collected_by_staff.full_name if order.collected_by_staff else None)
    )
    return out


def transition_order_status_by_staff(
    db: Session,
    order: Order,
    new_status: OrderStatus,
    staff_user: User,
    note: str | None = None,
) -> Order:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Manual preparation status transitions are disabled. Paid orders arrive automatically in Kitchen Orders and complete upon QR handover.",
    )
