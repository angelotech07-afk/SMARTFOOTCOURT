from datetime import datetime, timezone
import threading
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.models.enums import OrderStatus, PaymentStatus, ReservationStatus, StockMovementType
from app.models.menu import FoodItem, Inventory, StockMovement, StockReservation
from app.models.order import Order, OrderStatusHistory
from app.models.user import User

# Process-level re-entrant synchronization for SQLite thread concurrency + atomic SQL checks
_INVENTORY_LOCK = threading.RLock()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _to_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def lock_order_row(db: Session, order_id: int) -> Optional[Order]:
    """Load and row-lock an Order row (SELECT ... FOR UPDATE on PostgreSQL)."""
    dialect = db.bind.dialect.name if db.bind else "sqlite"
    q = db.query(Order).filter(Order.id == order_id)
    if dialect == "postgresql":
        q = q.with_for_update()
    order = q.first()
    if order is not None:
        db.refresh(order)
    return order


def _lock_inventories_by_food_ids(db: Session, food_item_ids: List[int]) -> Dict[int, Inventory]:
    """Load and row-lock Inventory rows in deterministic food_item_id order to prevent deadlocks."""
    sorted_ids = sorted(set(food_item_ids))
    if not sorted_ids:
        return {}
    dialect = db.bind.dialect.name if db.bind else "sqlite"
    q = (
        db.query(Inventory)
        .filter(Inventory.food_item_id.in_(sorted_ids))
        .order_by(Inventory.food_item_id.asc())
    )
    if dialect == "postgresql":
        q = q.with_for_update()
    rows = q.all()
    return {inv.food_item_id: inv for inv in rows}


def serialize_inventory_item(item: FoodItem) -> dict:
    inv = item.inventory
    current_stock = int(inv.current_stock) if inv else 0
    reserved_stock = int(inv.reserved_stock) if inv else 0
    daily_prepared = int(inv.daily_prepared_qty) if inv else 0
    threshold = int(inv.low_stock_threshold) if inv else 10
    unit = inv.unit if inv else "plates"
    last_restocked = inv.last_restocked_at if inv else item.updated_at
    updated_at = inv.updated_at if inv else item.updated_at

    is_out = current_stock <= 0
    is_low = 0 < current_stock <= threshold
    stock_status = "OUT_OF_STOCK" if is_out else ("LOW_STOCK" if is_low else "IN_STOCK")

    return {
        "food_item_id": item.id,
        "name": item.name,
        "category_id": item.category_id,
        "category_name": item.category.name if item.category else None,
        "subcategory": item.subcategory,
        "price": item.price,
        "image_url": item.image_url,
        "food_type": item.food_type,
        "is_available": item.is_available,
        "current_stock": current_stock,
        "reserved_stock": reserved_stock,
        "daily_prepared_qty": daily_prepared,
        "low_stock_threshold": threshold,
        "unit": unit,
        "last_restocked_at": last_restocked,
        "updated_at": updated_at,
        "is_low_stock": is_low,
        "is_out_of_stock": is_out,
        "stock_status": stock_status,
    }


def serialize_stock_movement(mov: StockMovement) -> dict:
    return {
        "id": mov.id,
        "food_item_id": mov.food_item_id,
        "food_item_name": mov.food_item.name if mov.food_item else f"Item #{mov.food_item_id}",
        "order_id": mov.order_id,
        "order_number": mov.order.order_number if mov.order else None,
        "performed_by_user_id": mov.performed_by_user_id,
        "performed_by_name": mov.performed_by.full_name if mov.performed_by else "System",
        "performed_by_role": mov.performed_by.role.value if mov.performed_by else "system",
        "movement_type": mov.movement_type,
        "previous_qty": mov.previous_qty,
        "change_qty": mov.change_qty,
        "new_qty": mov.new_qty,
        "reason": mov.reason,
        "notes": mov.notes,
        "created_at": mov.created_at,
    }


def record_stock_movement(
    db: Session,
    *,
    food_item_id: int,
    inventory_id: int,
    movement_type: StockMovementType,
    previous_qty: int,
    change_qty: int,
    new_qty: int,
    reason: str,
    order_id: Optional[int] = None,
    performed_by_user_id: Optional[int] = None,
    notes: Optional[str] = None,
) -> StockMovement:
    mov = StockMovement(
        food_item_id=food_item_id,
        inventory_id=inventory_id,
        order_id=order_id,
        performed_by_user_id=performed_by_user_id,
        movement_type=movement_type,
        previous_qty=previous_qty,
        change_qty=change_qty,
        new_qty=new_qty,
        reason=reason[:120],
        notes=notes,
    )
    db.add(mov)
    return mov


def get_inventory_alerts_summary(db: Session) -> dict:
    items = (
        db.query(FoodItem)
        .options(joinedload(FoodItem.inventory), joinedload(FoodItem.category))
        .order_by(FoodItem.name.asc())
        .all()
    )
    low_stock_items: List[dict] = []
    out_of_stock_items: List[dict] = []
    in_stock_count = 0

    for item in items:
        ser = serialize_inventory_item(item)
        if ser["is_out_of_stock"]:
            out_of_stock_items.append(ser)
        elif ser["is_low_stock"]:
            low_stock_items.append(ser)
        else:
            in_stock_count += 1

    low_stock_items.sort(key=lambda x: (x["current_stock"], x["name"].lower()))
    out_of_stock_items.sort(key=lambda x: x["name"].lower())

    return {
        "low_stock_count": len(low_stock_items),
        "out_of_stock_count": len(out_of_stock_items),
        "total_alert_count": len(low_stock_items) + len(out_of_stock_items),
        "in_stock_count": in_stock_count,
        "low_stock_items": low_stock_items,
        "out_of_stock_items": out_of_stock_items,
    }


def restock_food_item(
    db: Session,
    *,
    food_item_id: int,
    quantity: int,
    reason: str,
    actor_user: User,
    update_daily_prepared: bool = True,
    notes: Optional[str] = None,
) -> FoodItem:
    if quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Restock quantity must be at least 1.",
        )

    with _INVENTORY_LOCK:
        item = db.get(FoodItem, food_item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")

        inv_map = _lock_inventories_by_food_ids(db, [food_item_id])
        inv = inv_map.get(food_item_id)
        now = _utcnow()

        if inv is None:
            inv = Inventory(
                food_item_id=item.id,
                current_stock=0,
                reserved_stock=0,
                daily_prepared_qty=0,
                low_stock_threshold=10,
                unit="plates",
                last_restocked_at=now,
            )
            db.add(inv)
            db.flush()

        prev_qty = int(inv.current_stock)
        new_qty = prev_qty + int(quantity)
        inv.current_stock = new_qty
        if update_daily_prepared:
            inv.daily_prepared_qty = int(inv.daily_prepared_qty) + int(quantity)
        inv.last_restocked_at = now
        inv.updated_at = now

        record_stock_movement(
            db,
            food_item_id=item.id,
            inventory_id=inv.id,
            movement_type=StockMovementType.RESTOCK,
            previous_qty=prev_qty,
            change_qty=int(quantity),
            new_qty=new_qty,
            reason=reason.strip() or "Restock",
            performed_by_user_id=actor_user.id,
            notes=notes,
        )
        db.commit()
        db.refresh(item)
        return item


def update_item_availability(
    db: Session,
    *,
    food_item_id: int,
    is_available: bool,
) -> FoodItem:
    item = db.get(FoodItem, food_item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")
    item.is_available = is_available
    db.commit()
    db.refresh(item)
    return item


def update_inventory_settings(
    db: Session,
    *,
    food_item_id: int,
    actor_user: User,
    current_stock: Optional[int] = None,
    daily_prepared_qty: Optional[int] = None,
    low_stock_threshold: Optional[int] = None,
    unit: Optional[str] = None,
    reason: Optional[str] = None,
) -> FoodItem:
    with _INVENTORY_LOCK:
        item = db.get(FoodItem, food_item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")

        inv_map = _lock_inventories_by_food_ids(db, [food_item_id])
        inv = inv_map.get(food_item_id)
        now = _utcnow()
        if inv is None:
            inv = Inventory(
                food_item_id=item.id,
                current_stock=0,
                reserved_stock=0,
                daily_prepared_qty=0,
                low_stock_threshold=10,
                unit="plates",
                last_restocked_at=now,
            )
            db.add(inv)
            db.flush()

        if current_stock is not None and int(current_stock) != int(inv.current_stock):
            prev_qty = int(inv.current_stock)
            new_qty = int(current_stock)
            inv.current_stock = new_qty
            inv.last_restocked_at = now
            record_stock_movement(
                db,
                food_item_id=item.id,
                inventory_id=inv.id,
                movement_type=StockMovementType.MANUAL_ADJUSTMENT,
                previous_qty=prev_qty,
                change_qty=new_qty - prev_qty,
                new_qty=new_qty,
                reason=(reason or "Admin manual stock update").strip(),
                performed_by_user_id=actor_user.id,
            )

        if daily_prepared_qty is not None:
            inv.daily_prepared_qty = int(daily_prepared_qty)
        if low_stock_threshold is not None:
            inv.low_stock_threshold = int(low_stock_threshold)
        if unit is not None and unit.strip():
            inv.unit = unit.strip()[:30]
        inv.updated_at = now

        db.commit()
        db.refresh(item)
        return item


def reserve_stock_for_order_locked(
    db: Session,
    *,
    order: Order,
    items_map: Dict[int, FoodItem],
    qty_by_id: Dict[int, int],
    student_user_id: int,
) -> None:
    """
    Atomically validate and reserve inventory for all items of a new order.
    Must be invoked inside the caller's _INVENTORY_LOCK block / DB transaction before commit.
    """
    sorted_ids = sorted(qty_by_id.keys())
    inv_map = _lock_inventories_by_food_ids(db, sorted_ids)
    now = _utcnow()

    # Pre-validate availability, category status, inventory existence, and stock levels
    for fid in sorted_ids:
        fi = items_map[fid]
        qty = qty_by_id[fid]
        if not fi.is_available or (fi.category and not fi.category.is_active):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"'{fi.name}' is currently unavailable.",
            )
        inv = inv_map.get(fid)
        if inv is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Inventory record is missing for '{fi.name}'. Cannot place order.",
            )
        if int(inv.current_stock) <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"'{fi.name}' is out of stock.",
            )
        if int(inv.current_stock) < qty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Only {inv.current_stock} left in stock for '{fi.name}'.",
            )

    # Execute conditional atomic updates & write StockReservation + StockMovement entries
    for fid in sorted_ids:
        fi = items_map[fid]
        inv = inv_map[fid]
        qty = int(qty_by_id[fid])
        prev_qty = int(inv.current_stock)

        res = db.execute(
            text(
                "UPDATE inventory "
                "SET current_stock = current_stock - :qty, "
                "    reserved_stock = reserved_stock + :qty, "
                "    updated_at = :now "
                "WHERE id = :inv_id AND current_stock >= :qty"
            ),
            {"qty": qty, "now": now, "inv_id": inv.id},
        )
        if res.rowcount == 0:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for '{fi.name}' due to concurrent reservation.",
            )

        new_qty = prev_qty - qty
        db.expire(inv)

        db.add(
            StockReservation(
                order_id=order.id,
                food_item_id=fid,
                inventory_id=inv.id,
                quantity=qty,
                status=ReservationStatus.RESERVED,
                reserved_at=now,
                updated_at=now,
            )
        )
        record_stock_movement(
            db,
            food_item_id=fid,
            inventory_id=inv.id,
            order_id=order.id,
            performed_by_user_id=student_user_id,
            movement_type=StockMovementType.ORDER_RESERVED,
            previous_qty=prev_qty,
            change_qty=-qty,
            new_qty=new_qty,
            reason=f"Reserved for order {order.order_number}",
        )


def confirm_reservation_for_order(
    db: Session,
    *,
    order: Order,
    student_user_id: int,
) -> None:
    """Confirm active stock reservations upon successful payment, never deducting stock twice."""
    with _INVENTORY_LOCK:
        now = _utcnow()
        dialect = db.bind.dialect.name if db.bind else "sqlite"
        q = (
            db.query(StockReservation)
            .filter(StockReservation.order_id == order.id)
            .order_by(StockReservation.food_item_id.asc())
        )
        if dialect == "postgresql":
            q = q.with_for_update()
        reservations = q.all()

        if reservations:
            inv_map = _lock_inventories_by_food_ids(db, [r.food_item_id for r in reservations])
            for res_row in reservations:
                if res_row.status == ReservationStatus.CONSUMED:
                    # Idempotent guard: already consumed
                    continue
                if res_row.status in (ReservationStatus.RELEASED, ReservationStatus.RESTORED):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Stock reservation for order {order.order_number} was already released.",
                    )

                upd = db.execute(
                    text(
                        "UPDATE stock_reservations "
                        "SET status = :consumed, confirmed_at = :now, updated_at = :now "
                        "WHERE id = :rid AND status = :reserved"
                    ),
                    {
                        "consumed": ReservationStatus.CONSUMED.value,
                        "now": now,
                        "rid": res_row.id,
                        "reserved": ReservationStatus.RESERVED.value,
                    },
                )
                if upd.rowcount == 0:
                    continue

                inv = inv_map.get(res_row.food_item_id)
                if inv:
                    db.execute(
                        text(
                            "UPDATE inventory "
                            "SET reserved_stock = CASE WHEN reserved_stock >= :qty THEN reserved_stock - :qty ELSE 0 END, "
                            "    updated_at = :now "
                            "WHERE id = :inv_id"
                        ),
                        {"qty": int(res_row.quantity), "now": now, "inv_id": inv.id},
                    )
                    db.expire(inv)
                    curr = int(inv.current_stock)
                    record_stock_movement(
                        db,
                        food_item_id=res_row.food_item_id,
                        inventory_id=inv.id,
                        order_id=order.id,
                        performed_by_user_id=student_user_id,
                        movement_type=StockMovementType.PAYMENT_CONFIRMED,
                        previous_qty=curr,
                        change_qty=0,
                        new_qty=curr,
                        reason=f"Payment confirmed; {res_row.quantity} reserved unit(s) consumed for {order.order_number}",
                    )
            return

        # Legacy fallback: orders created before 0007 migration with no StockReservation rows
        food_ids = sorted({it.food_item_id for it in order.items})
        inv_map = _lock_inventories_by_food_ids(db, food_ids)
        for item in sorted(order.items, key=lambda it: it.food_item_id):
            inv = inv_map.get(item.food_item_id)
            if inv is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Inventory record missing for '{item.item_name_snapshot}'.",
                )
            qty = int(item.quantity)
            prev_qty = int(inv.current_stock)
            if prev_qty < qty:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock for '{item.item_name_snapshot}'.",
                )
            upd = db.execute(
                text(
                    "UPDATE inventory "
                    "SET current_stock = current_stock - :qty, updated_at = :now "
                    "WHERE id = :inv_id AND current_stock >= :qty"
                ),
                {"qty": qty, "now": now, "inv_id": inv.id},
            )
            if upd.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock for '{item.item_name_snapshot}'.",
                )
            db.expire(inv)
            db.add(
                StockReservation(
                    order_id=order.id,
                    food_item_id=item.food_item_id,
                    inventory_id=inv.id,
                    quantity=qty,
                    status=ReservationStatus.CONSUMED,
                    reserved_at=now,
                    confirmed_at=now,
                    updated_at=now,
                )
            )
            record_stock_movement(
                db,
                food_item_id=item.food_item_id,
                inventory_id=inv.id,
                order_id=order.id,
                performed_by_user_id=student_user_id,
                movement_type=StockMovementType.PAYMENT_CONFIRMED,
                previous_qty=prev_qty,
                change_qty=-qty,
                new_qty=prev_qty - qty,
                reason=f"Payment confirmed (legacy order {order.order_number})",
            )


def release_reservation_for_order(
    db: Session,
    *,
    order: Order,
    reason: str,
    performed_by_user_id: Optional[int] = None,
) -> int:
    """Release RESERVED stock back to current_stock exactly once (idempotent)."""
    with _INVENTORY_LOCK:
        now = _utcnow()
        dialect = db.bind.dialect.name if db.bind else "sqlite"
        q = (
            db.query(StockReservation)
            .filter(
                StockReservation.order_id == order.id,
                StockReservation.status == ReservationStatus.RESERVED,
            )
            .order_by(StockReservation.food_item_id.asc())
        )
        if dialect == "postgresql":
            q = q.with_for_update()
        reservations = q.all()
        if not reservations:
            return 0

        inv_map = _lock_inventories_by_food_ids(db, [r.food_item_id for r in reservations])
        released_units = 0

        for res_row in reservations:
            upd = db.execute(
                text(
                    "UPDATE stock_reservations "
                    "SET status = :released, released_at = :now, updated_at = :now "
                    "WHERE id = :rid AND status = :reserved"
                ),
                {
                    "released": ReservationStatus.RELEASED.value,
                    "now": now,
                    "rid": res_row.id,
                    "reserved": ReservationStatus.RESERVED.value,
                },
            )
            if upd.rowcount == 0:
                continue

            qty = int(res_row.quantity)
            released_units += qty
            inv = inv_map.get(res_row.food_item_id)
            if inv:
                prev_qty = int(inv.current_stock)
                db.execute(
                    text(
                        "UPDATE inventory "
                        "SET current_stock = current_stock + :qty, "
                        "    reserved_stock = CASE WHEN reserved_stock >= :qty THEN reserved_stock - :qty ELSE 0 END, "
                        "    updated_at = :now "
                        "WHERE id = :inv_id"
                    ),
                    {"qty": qty, "now": now, "inv_id": inv.id},
                )
                db.expire(inv)
                record_stock_movement(
                    db,
                    food_item_id=res_row.food_item_id,
                    inventory_id=inv.id,
                    order_id=order.id,
                    performed_by_user_id=performed_by_user_id,
                    movement_type=StockMovementType.RESERVATION_RELEASED,
                    previous_qty=prev_qty,
                    change_qty=qty,
                    new_qty=prev_qty + qty,
                    reason=reason,
                )
        return released_units


def restore_stock_for_cancelled_paid_order(
    db: Session,
    *,
    order: Order,
    reason: str,
    performed_by_user_id: int,
) -> int:
    """Restore consumed stock back to current_stock exactly once when an eligible paid order is cancelled."""
    with _INVENTORY_LOCK:
        now = _utcnow()
        dialect = db.bind.dialect.name if db.bind else "sqlite"
        q = (
            db.query(StockReservation)
            .filter(StockReservation.order_id == order.id)
            .order_by(StockReservation.food_item_id.asc())
        )
        if dialect == "postgresql":
            q = q.with_for_update()
        reservations = q.all()
        restored_units = 0

        if reservations:
            inv_map = _lock_inventories_by_food_ids(db, [r.food_item_id for r in reservations])
            for res_row in reservations:
                if res_row.status != ReservationStatus.CONSUMED:
                    continue
                upd = db.execute(
                    text(
                        "UPDATE stock_reservations "
                        "SET status = :restored, restored_at = :now, updated_at = :now "
                        "WHERE id = :rid AND status = :consumed"
                    ),
                    {
                        "restored": ReservationStatus.RESTORED.value,
                        "now": now,
                        "rid": res_row.id,
                        "consumed": ReservationStatus.CONSUMED.value,
                    },
                )
                if upd.rowcount == 0:
                    continue

                qty = int(res_row.quantity)
                restored_units += qty
                inv = inv_map.get(res_row.food_item_id)
                if inv:
                    prev_qty = int(inv.current_stock)
                    db.execute(
                        text(
                            "UPDATE inventory "
                            "SET current_stock = current_stock + :qty, updated_at = :now "
                            "WHERE id = :inv_id"
                        ),
                        {"qty": qty, "now": now, "inv_id": inv.id},
                    )
                    db.expire(inv)
                    record_stock_movement(
                        db,
                        food_item_id=res_row.food_item_id,
                        inventory_id=inv.id,
                        order_id=order.id,
                        performed_by_user_id=performed_by_user_id,
                        movement_type=StockMovementType.ORDER_CANCELLED_RESTORE,
                        previous_qty=prev_qty,
                        change_qty=qty,
                        new_qty=prev_qty + qty,
                        reason=reason,
                    )
            return restored_units

        # Legacy pre-migration paid order with no StockReservation rows
        food_ids = sorted({it.food_item_id for it in order.items})
        inv_map = _lock_inventories_by_food_ids(db, food_ids)
        for item in sorted(order.items, key=lambda it: it.food_item_id):
            inv = inv_map.get(item.food_item_id)
            if not inv:
                continue
            qty = int(item.quantity)
            prev_qty = int(inv.current_stock)
            db.add(
                StockReservation(
                    order_id=order.id,
                    food_item_id=item.food_item_id,
                    inventory_id=inv.id,
                    quantity=qty,
                    status=ReservationStatus.RESTORED,
                    reserved_at=order.created_at,
                    confirmed_at=order.confirmed_at or order.created_at,
                    restored_at=now,
                    updated_at=now,
                )
            )
            db.execute(
                text(
                    "UPDATE inventory "
                    "SET current_stock = current_stock + :qty, updated_at = :now "
                    "WHERE id = :inv_id"
                ),
                {"qty": qty, "now": now, "inv_id": inv.id},
            )
            db.expire(inv)
            restored_units += qty
            record_stock_movement(
                db,
                food_item_id=item.food_item_id,
                inventory_id=inv.id,
                order_id=order.id,
                performed_by_user_id=performed_by_user_id,
                movement_type=StockMovementType.ORDER_CANCELLED_RESTORE,
                previous_qty=prev_qty,
                change_qty=qty,
                new_qty=prev_qty + qty,
                reason=reason,
            )
        return restored_units
