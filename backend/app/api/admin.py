import asyncio
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
import razorpay
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_admin
from app.core.security import hash_password
from app.database.session import get_db
from app.models.analytics import FoodWastageRecord
from app.models.enums import (
    COLLECTABLE_ORDER_STATUSES,
    COLLECTED_ORDER_STATUSES,
    OrderStatus,
    PaymentProvider,
    PaymentStatus,
    UserRole,
)
from app.models.menu import FoodItem
from app.models.order import Order, OrderItem, OrderStatusHistory, Payment
from app.models.user import StaffProfile, User
from app.schemas.admin import WastageRecordCreate
from app.schemas.auth import StaffCreateRequest, UserOut, UserStatusUpdate
from app.schemas.order import (
    AdminLanesUpdateRequest,
    OrderOut,
    PaidOrderCancelRequest,
    PaymentOut,
    PickupLaneConfigOut,
)
from app.services.inventory_service import (
    _INVENTORY_LOCK,
    _to_utc,
    get_inventory_alerts_summary,
    lock_order_row,
    restore_stock_for_cancelled_paid_order,
)
from app.services.order_service import serialize_order
from app.services.pickup_service import _HANDOVER_LOCK, LANE_CODES, ensure_default_lanes, get_display_board_state
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/admin", tags=["Admin Management"])


@router.get("/overview")
def admin_overview(
    include_sample: bool = Query(default=True),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    now = datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_students = db.query(User).filter(User.role == UserRole.STUDENT).count()
    total_staff = db.query(User).filter(User.role == UserRole.STAFF).count()
    total_menu_items = db.query(FoodItem).count()

    order_q = db.query(Order)
    if not include_sample:
        order_q = order_q.filter(Order.is_sample_data.is_(False))
    orders = order_q.all()

    paid_orders = [
        o for o in orders
        if any(p.status == PaymentStatus.SUCCESSFUL for p in o.payments)
        and o.status != OrderStatus.CANCELLED
    ]
    total_revenue = sum((Decimal(o.total_amount) for o in paid_orders), Decimal("0.00"))

    def _to_utc_local(dt: datetime) -> datetime:
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

    todays_paid = [o for o in paid_orders if _to_utc_local(o.created_at) >= start_of_day]
    todays_revenue = sum((Decimal(o.total_amount) for o in todays_paid), Decimal("0.00"))

    uncollected_orders = sum(1 for o in paid_orders if o.status in COLLECTABLE_ORDER_STATUSES)
    collected_orders = sum(1 for o in orders if o.status in COLLECTED_ORDER_STATUSES)
    cancelled_orders = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)

    live_orders_count = sum(1 for o in orders if not o.is_sample_data)
    sample_orders_count = sum(1 for o in orders if o.is_sample_data)

    rack_breakdown = {
        code: {
            "rack": f"Rack {code}",
            "total": sum(1 for o in paid_orders if o.pickup_lane == code),
            "uncollected": sum(1 for o in paid_orders if o.pickup_lane == code and o.status in COLLECTABLE_ORDER_STATUSES),
            "collected": sum(1 for o in paid_orders if o.pickup_lane == code and o.status in COLLECTED_ORDER_STATUSES),
        }
        for code in LANE_CODES
    }

    successful_payments_count = db.query(Payment).filter(Payment.status == PaymentStatus.SUCCESSFUL).count()

    # Quick top items & peak hours summary for Executive Overview
    paid_ids = [o.id for o in paid_orders]
    item_counts = {}
    hour_counts = {}
    for o in paid_orders:
        hr = _to_utc_local(o.created_at).hour
        hour_counts[hr] = hour_counts.get(hr, 0) + 1
    if paid_ids:
        for oi in db.query(OrderItem).filter(OrderItem.order_id.in_(paid_ids)).all():
            cur = item_counts.get(oi.item_name_snapshot, {"name": oi.item_name_snapshot, "quantity": 0})
            cur["quantity"] += int(oi.quantity)
            item_counts[oi.item_name_snapshot] = cur

    popular_items = sorted(item_counts.values(), key=lambda x: x["quantity"], reverse=True)[:5]
    peak_hours = [
        {"hour": f"{h:02d}:00", "orders": c}
        for h, c in sorted(hour_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
    ]

    return {
        "total_students": total_students,
        "total_staff": total_staff,
        "total_menu_items": total_menu_items,
        "total_orders": len(orders),
        "paid_orders_count": len(paid_orders),
        "successful_payments_count": successful_payments_count,
        "live_orders_count": live_orders_count,
        "sample_orders_count": sample_orders_count,
        "total_revenue": float(total_revenue),
        "todays_revenue": float(todays_revenue),
        "pending_orders": uncollected_orders,
        "uncollected_orders": uncollected_orders,
        "completed_orders": collected_orders,
        "collected_orders": collected_orders,
        "cancelled_orders": cancelled_orders,
        "rack_breakdown": rack_breakdown,
        "popular_items": popular_items,
        "peak_hours": peak_hours,
    }


@router.get("/users", response_model=List[UserOut])
def list_users(
    role: Optional[UserRole] = Query(default=None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(User)
    if role is not None:
        q = q.filter(User.role == role)
    users = q.order_by(User.created_at.desc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("/staff", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff_account(
    payload: StaffCreateRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    emp_code = payload.employee_code.strip().upper()
    if db.query(StaffProfile).filter(StaffProfile.employee_code == emp_code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee code already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.STAFF,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = StaffProfile(
        user_id=user.id,
        employee_code=emp_code,
        counter_name=payload.counter_name.strip(),
        shift=payload.shift.strip(),
        phone=payload.phone.strip() if payload.phone else None,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/users/{user_id}/status", response_model=UserOut)
def toggle_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin_user.id and not payload.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate your own admin account.")
    user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/orders", response_model=List[OrderOut])
def admin_list_orders(
    include_sample: bool = Query(default=False),
    status_filter: Optional[OrderStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(Order)
    if not include_sample:
        q = q.filter(Order.is_sample_data.is_(False))
    if status_filter is not None:
        q = q.filter(Order.status == status_filter)
    orders = q.order_by(Order.created_at.desc()).limit(limit).all()
    return [serialize_order(o) for o in orders]


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
async def admin_cancel_paid_order(
    order_id: int,
    payload: PaidOrderCancelRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """
    Cancel an eligible paid uncollected order safely across processes:
    - Simulated payments finalize in one short locked transaction (no fake monetary refund claim).
    - Gateway (Razorpay test) refunds use a 2-phase Cancellation Pending transition so no DB lock
      is held during external HTTP calls while concurrent QR collection and duplicate refunds stay blocked.
    """
    settings = get_settings()
    reason = payload.reason.strip()
    now = datetime.now(timezone.utc)

    # Phase 1: Lock Order row, validate eligibility, and either finalize (simulated) or claim CANCELLATION_PENDING
    with _HANDOVER_LOCK:
        with _INVENTORY_LOCK:
            order = lock_order_row(db, order_id)
            if not order:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

            if order.status == OrderStatus.CANCELLED:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Order is already cancelled.",
                )
            if order.status in COLLECTED_ORDER_STATUSES or order.collected_at is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Collected orders cannot be cancelled or restored to stock.",
                )
            if order.status == OrderStatus.AWAITING_PAYMENT:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unpaid orders should be cancelled via the unpaid cancellation workflow.",
                )

            if order.status == OrderStatus.CANCELLATION_PENDING:
                # Prevent duplicate simultaneous refund HTTP calls; allow stale recovery after 120s
                upd_at = _to_utc(order.updated_at)
                if upd_at and (now - upd_at) < timedelta(seconds=120):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Order cancellation and refund are already in progress.",
                    )
                restore_status = OrderStatus.PAID.value
                allowed_claim = [OrderStatus.CANCELLATION_PENDING.value]
            elif order.status in COLLECTABLE_ORDER_STATUSES:
                restore_status = order.status.value
                allowed_claim = [s.value for s in COLLECTABLE_ORDER_STATUSES]
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Order cannot be cancelled in status '{order.status.value}'.",
                )

            paid_payments = [p for p in order.payments if p.status == PaymentStatus.SUCCESSFUL]
            if not paid_payments:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No successful payment found for this order.",
                )

            gateway_payments = [p for p in paid_payments if p.provider != PaymentProvider.SIMULATED_ACADEMIC]
            if not gateway_payments:
                # Fast path for SIMULATED_ACADEMIC (zero external HTTP call)
                placeholders = ", ".join(f":st_{i}" for i in range(len(allowed_claim)))
                params = {
                    "cancelled": OrderStatus.CANCELLED.value,
                    "now": now,
                    "oid": order.id,
                    **{f"st_{i}": v for i, v in enumerate(allowed_claim)},
                }
                upd = db.execute(
                    text(
                        "UPDATE orders SET status = :cancelled, updated_at = :now "
                        f"WHERE id = :oid AND collected_at IS NULL AND status IN ({placeholders})"
                    ),
                    params,
                )
                if upd.rowcount == 0:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Order state changed concurrently and could not be cancelled.",
                    )
                for pay in paid_payments:
                    pay.status = PaymentStatus.REFUNDED
                    pay.failure_reason = f"Academic simulated payment voided: {reason}"[:255]
                    pay.raw_meta_json = json.dumps(
                        {
                            "mode": pay.provider.value,
                            "simulated": True,
                            "real_money_refunded": False,
                            "reversal_reason": reason,
                        }
                    )
                if order.qr_token:
                    order.qr_token.is_used = True
                    order.qr_token.used_at = order.qr_token.used_at or now
                    order.qr_token.expires_at = now
                restored_units = restore_stock_for_cancelled_paid_order(
                    db,
                    order=order,
                    reason=f"Paid order {order.order_number} cancelled by admin: {reason}",
                    performed_by_user_id=admin_user.id,
                )
                db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status=restore_status,
                        to_status=OrderStatus.CANCELLED.value,
                        changed_by_user_id=admin_user.id,
                        note=f"Cancelled by admin ({admin_user.full_name}): {reason}. Restored {restored_units} stock unit(s).",
                    )
                )
                db.commit()
                db.expire_all()
                updated = db.get(Order, order.id)
            else:
                # Validate gateway refund prerequisites BEFORE entering CANCELLATION_PENDING
                for pay in gateway_payments:
                    if not settings.razorpay_configured or not pay.razorpay_payment_id:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Razorpay test credentials or payment ID missing; cannot verify gateway refund.",
                        )
                placeholders = ", ".join(f":st_{i}" for i in range(len(allowed_claim)))
                params = {
                    "pending": OrderStatus.CANCELLATION_PENDING.value,
                    "now": now,
                    "oid": order.id,
                    **{f"st_{i}": v for i, v in enumerate(allowed_claim)},
                }
                upd = db.execute(
                    text(
                        "UPDATE orders SET status = :pending, updated_at = :now "
                        f"WHERE id = :oid AND collected_at IS NULL AND status IN ({placeholders})"
                    ),
                    params,
                )
                if upd.rowcount == 0:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Order state changed concurrently and could not enter cancellation.",
                    )
                db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status=restore_status,
                        to_status=OrderStatus.CANCELLATION_PENDING.value,
                        changed_by_user_id=admin_user.id,
                        note=f"Initiated gateway refund for cancellation: {reason}",
                    )
                )
                db.commit()
                db.expire_all()
                gateway_jobs = [
                    (
                        pay.id,
                        pay.razorpay_payment_id,
                        int((Decimal(pay.amount) * Decimal("100")).quantize(Decimal("1"))),
                    )
                    for pay in gateway_payments
                ]
                updated = None

    if updated is None:
        # Phase 2: External Razorpay HTTP refund OUTSIDE DB lock/transaction
        refund_results = {}
        try:
            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            for pay_id, rp_pid, amount_paise in gateway_jobs:
                refund_results[pay_id] = await asyncio.to_thread(client.payment.refund, rp_pid, amount_paise)
        except Exception as exc:
            # Refund failed -> atomically revert CANCELLATION_PENDING back to restore_status; do NOT restore stock
            revert_now = datetime.now(timezone.utc)
            with _HANDOVER_LOCK:
                with _INVENTORY_LOCK:
                    locked = lock_order_row(db, order_id)
                    if locked and locked.status == OrderStatus.CANCELLATION_PENDING:
                        db.execute(
                            text(
                                "UPDATE orders SET status = :restore_st, updated_at = :now "
                                "WHERE id = :oid AND status = :pending"
                            ),
                            {
                                "restore_st": restore_status,
                                "now": revert_now,
                                "oid": order_id,
                                "pending": OrderStatus.CANCELLATION_PENDING.value,
                            },
                        )
                        db.add(
                            OrderStatusHistory(
                                order_id=order_id,
                                from_status=OrderStatus.CANCELLATION_PENDING.value,
                                to_status=restore_status,
                                changed_by_user_id=admin_user.id,
                                note=f"Gateway refund failed; reverted cancellation without restoring stock: {str(exc)[:140]}",
                            )
                        )
                        db.commit()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Razorpay test refund failed: {exc}",
            )

        # Phase 3: Finalize cancellation & restore consumed stock inside short locked DB transaction
        fin_now = datetime.now(timezone.utc)
        with _HANDOVER_LOCK:
            with _INVENTORY_LOCK:
                order = lock_order_row(db, order_id)
                if not order:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
                upd = db.execute(
                    text(
                        "UPDATE orders SET status = :cancelled, updated_at = :now "
                        "WHERE id = :oid AND collected_at IS NULL AND status = :pending"
                    ),
                    {
                        "cancelled": OrderStatus.CANCELLED.value,
                        "now": fin_now,
                        "oid": order.id,
                        "pending": OrderStatus.CANCELLATION_PENDING.value,
                    },
                )
                if upd.rowcount == 0:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Order state changed concurrently before cancellation finalized.",
                    )
                for pay in order.payments:
                    if pay.id in refund_results:
                        pay.status = PaymentStatus.REFUNDED
                        pay.failure_reason = f"Razorpay test refund processed: {reason}"[:255]
                        pay.raw_meta_json = json.dumps(
                            {"mode": pay.provider.value, "simulated": False, "refund": refund_results[pay.id]}
                        )
                    elif pay.status == PaymentStatus.SUCCESSFUL and pay.provider == PaymentProvider.SIMULATED_ACADEMIC:
                        pay.status = PaymentStatus.REFUNDED
                        pay.failure_reason = f"Academic simulated payment voided: {reason}"[:255]
                        pay.raw_meta_json = json.dumps(
                            {
                                "mode": pay.provider.value,
                                "simulated": True,
                                "real_money_refunded": False,
                                "reversal_reason": reason,
                            }
                        )
                if order.qr_token:
                    order.qr_token.is_used = True
                    order.qr_token.used_at = order.qr_token.used_at or fin_now
                    order.qr_token.expires_at = fin_now
                restored_units = restore_stock_for_cancelled_paid_order(
                    db,
                    order=order,
                    reason=f"Paid order {order.order_number} cancelled by admin: {reason}",
                    performed_by_user_id=admin_user.id,
                )
                db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status=OrderStatus.CANCELLATION_PENDING.value,
                        to_status=OrderStatus.CANCELLED.value,
                        changed_by_user_id=admin_user.id,
                        note=f"Cancelled by admin ({admin_user.full_name}): {reason}. Restored {restored_units} stock unit(s).",
                    )
                )
                db.commit()
                db.expire_all()
                updated = db.get(Order, order.id)

    serialized = serialize_order(updated)
    await ws_manager.notify_order_event(updated.student_id, "order_cancelled", serialized)
    await ws_manager.broadcast_display_board(get_display_board_state(db))
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return serialized


@router.get("/transactions", response_model=List[PaymentOut])
def admin_list_transactions(
    status_filter: Optional[PaymentStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=150, ge=1, le=500),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(Payment)
    if status_filter is not None:
        q = q.filter(Payment.status == status_filter)
    return q.order_by(Payment.created_at.desc()).limit(limit).all()


@router.post("/wastage", status_code=status.HTTP_201_CREATED)
def record_food_wastage(
    payload: WastageRecordCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    item = db.get(FoodItem, payload.food_item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")

    surplus = max(0, payload.prepared_qty - payload.ordered_qty)
    record = FoodWastageRecord(
        food_item_id=payload.food_item_id,
        record_date=payload.record_date,
        prepared_qty=payload.prepared_qty,
        ordered_qty=payload.ordered_qty,
        estimated_surplus_qty=surplus,
        recorded_wastage_qty=payload.recorded_wastage_qty,
        is_measured=payload.recorded_wastage_qty is not None,
        notes=payload.notes,
        is_sample_data=False,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {
        "id": record.id,
        "food_item_id": record.food_item_id,
        "food_item_name": item.name,
        "record_date": record.record_date.isoformat(),
        "prepared_qty": record.prepared_qty,
        "ordered_qty": record.ordered_qty,
        "estimated_surplus_qty": record.estimated_surplus_qty,
        "recorded_wastage_qty": record.recorded_wastage_qty,
        "is_measured": record.is_measured,
    }


@router.get("/reports/orders.csv")
def export_orders_csv(
    include_sample: bool = Query(default=False),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(Order)
    if not include_sample:
        q = q.filter(Order.is_sample_data.is_(False))
    orders = q.order_by(Order.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Order Number", "Student Name", "Status", "Subtotal (INR)", "Tax (INR)", "Total (INR)", "Sample Data", "Created At"])
    for o in orders:
        writer.writerow([
            o.order_number,
            o.student.full_name if o.student else "Unknown",
            o.status.value,
            f"{o.subtotal:.2f}",
            f"{o.tax_amount:.2f}",
            f"{o.total_amount:.2f}",
            "Yes" if o.is_sample_data else "No",
            o.created_at.isoformat(),
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=smartfoodcourt_orders_report.csv"},
    )


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _build_admin_lanes_dashboard(db: Session) -> dict:
    lanes = ensure_default_lanes(db)
    orders = (
        db.query(Order)
        .filter(
            Order.is_sample_data.is_(False),
            Order.status.notin_([OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED]),
        )
        .order_by(Order.created_at.desc())
        .all()
    )

    now = datetime.now(timezone.utc)
    prep_durations: List[float] = []
    collect_durations: List[float] = []
    uncollected_orders: List[dict] = []

    lane_stats = {
        l.lane_code: {
            "config": PickupLaneConfigOut.model_validate(l).model_dump(mode="json"),
            "total_assigned": 0,
            "ready_count": 0,
            "pending_count": 0,
            "delayed_count": 0,
            "collected_count": 0,
            "orders": [],
        }
        for l in lanes
    }

    for o in orders:
        conf_dt = _to_utc(o.confirmed_at or o.created_at)
        pack_dt = _to_utc(o.packed_at)
        coll_dt = _to_utc(o.collected_at)

        if conf_dt and pack_dt and pack_dt >= conf_dt:
            prep_durations.append((pack_dt - conf_dt).total_seconds() / 60.0)
        if pack_dt and coll_dt and coll_dt >= pack_dt:
            collect_durations.append((coll_dt - pack_dt).total_seconds() / 60.0)

        is_delayed = bool(
            o.status not in COLLECTED_ORDER_STATUSES
            and conf_dt
            and (now - conf_dt).total_seconds() > 900
        )

        ser = serialize_order(o)
        ser["is_delayed"] = is_delayed

        if o.status in COLLECTABLE_ORDER_STATUSES:
            uncollected_orders.append(ser)

        st = lane_stats.get(o.pickup_lane)
        if st:
            st["total_assigned"] += 1
            st["orders"].append(ser)
            if o.status in COLLECTABLE_ORDER_STATUSES:
                st["ready_count"] += 1
                st["pending_count"] += 1
            elif o.status in COLLECTED_ORDER_STATUSES:
                st["collected_count"] += 1
            if is_delayed:
                st["delayed_count"] += 1

    active_count = sum(1 for l in lanes if l.is_active)
    return {
        "active_lane_count": active_count,
        "lanes": [lane_stats[c] for c in LANE_CODES],
        "uncollected_orders": uncollected_orders,
        "avg_prep_time_minutes": round(sum(prep_durations) / len(prep_durations), 2) if prep_durations else 0.0,
        "avg_collection_time_minutes": round(sum(collect_durations) / len(collect_durations), 2) if collect_durations else 0.0,
    }


@router.get("/pickup/lanes")
def admin_pickup_lanes_overview(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return _build_admin_lanes_dashboard(db)


@router.put("/pickup/lanes")
async def admin_update_pickup_lanes(
    payload: AdminLanesUpdateRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    lanes = ensure_default_lanes(db)
    by_code = {l.lane_code: l for l in lanes}

    if payload.active_lane_count is not None:
        for idx, code in enumerate(LANE_CODES):
            by_code[code].is_active = idx < payload.active_lane_count

    if payload.lanes:
        for item in payload.lanes:
            target = by_code.get(item.lane_code)
            if not target:
                continue
            if item.is_active is not None:
                target.is_active = item.is_active
            if item.capacity_weight is not None:
                target.capacity_weight = item.capacity_weight
            if item.rack_count is not None:
                target.rack_count = item.rack_count

    if not any(l.is_active for l in lanes):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one pickup lane must remain active.",
        )

    db.commit()
    await ws_manager.broadcast_display_board(get_display_board_state(db))
    return _build_admin_lanes_dashboard(db)
