from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import hmac
import json
import secrets
from typing import Dict, Any

import razorpay
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import OrderStatus, PaymentProvider, PaymentStatus
from app.models.order import Order, OrderStatusHistory, Payment
from app.services.inventory_service import (
    _INVENTORY_LOCK,
    confirm_reservation_for_order,
    lock_order_row,
    release_reservation_for_order,
)
from app.services.pickup_service import assign_pickup_token_to_order
from app.services.qr_service import issue_qr_token_for_order


def _compute_hmac_signature(order_id_str: str, payment_id_str: str, secret: str) -> str:
    msg = f"{order_id_str}|{payment_id_str}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def initiate_payment_for_order(
    db: Session,
    order: Order,
    student_id: int,
    idempotency_key: str | None = None,
) -> Dict[str, Any]:
    settings = get_settings()

    if order.student_id != student_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this order.")

    with _INVENTORY_LOCK:
        locked_order = lock_order_row(db, order.id)
        if not locked_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

        if locked_order.status == OrderStatus.CANCELLED:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled orders cannot be paid.")
        if locked_order.status == OrderStatus.CANCELLATION_PENDING:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order cancellation is in progress.")

        existing_success = next((p for p in locked_order.payments if p.status == PaymentStatus.SUCCESSFUL), None)
        if existing_success:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Payment has already been completed for this order.",
            )
        order = locked_order

    if idempotency_key:
        existing_idem = db.query(Payment).filter(Payment.idempotency_key == idempotency_key).first()
        if existing_idem:
            if existing_idem.order_id != order.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Idempotency key belongs to another order.")
            is_sim = existing_idem.provider == PaymentProvider.SIMULATED_ACADEMIC
            sig_preview = (
                _compute_hmac_signature(existing_idem.razorpay_order_id, f"sim_pay_{existing_idem.id}", settings.SECRET_KEY)
                if is_sim
                else None
            )
            return {
                "payment_id": existing_idem.id,
                "order_id": order.id,
                "order_number": order.order_number,
                "amount": existing_idem.amount,
                "amount_paise": int((existing_idem.amount * Decimal("100")).quantize(Decimal("1"))),
                "currency": existing_idem.currency,
                "mode": existing_idem.provider.value,
                "is_simulated": is_sim,
                "razorpay_key_id": settings.RAZORPAY_KEY_ID if not is_sim else None,
                "razorpay_order_id": existing_idem.razorpay_order_id,
                "idempotency_key": existing_idem.idempotency_key,
                "simulation_signature_preview": sig_preview,
                "disclaimer": (
                    "ACADEMIC SIMULATED PAYMENT MODE: Razorpay keys are not configured. No real money or card data is processed."
                    if is_sim
                    else "RAZORPAY TEST MODE: Using test gateway credentials only."
                ),
            }

    amount_paise = int((order.total_amount * Decimal("100")).quantize(Decimal("1")))
    idem_key = idempotency_key or f"idem_{order.order_number}_{secrets.token_hex(6)}"

    if settings.razorpay_configured:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        try:
            rp_order = client.order.create(
                {
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": order.order_number,
                    "notes": {"smartcanteen_order_id": str(order.id)},
                }
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to create Razorpay test order: {exc}",
            )
        provider = PaymentProvider.RAZORPAY_TEST
        rp_order_id = rp_order["id"]
        is_simulated = False
        disclaimer = "RAZORPAY TEST MODE: Using test gateway credentials only."
    else:
        if not settings.ALLOW_SIMULATED_PAYMENT_FALLBACK:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Payment gateway credentials are not configured.",
            )
        provider = PaymentProvider.SIMULATED_ACADEMIC
        rp_order_id = f"sim_order_{order.id}_{secrets.token_hex(5)}"
        is_simulated = True
        disclaimer = (
            "ACADEMIC SIMULATED PAYMENT MODE: Razorpay TEST credentials are not configured in .env. "
            "This transaction is a clearly labelled academic simulation, not a real payment."
        )

    payment = Payment(
        order_id=order.id,
        student_id=student_id,
        provider=provider,
        razorpay_order_id=rp_order_id,
        idempotency_key=idem_key,
        amount=order.total_amount,
        currency="INR",
        status=PaymentStatus.PENDING,
        raw_meta_json=json.dumps({"mode": provider.value, "simulated": is_simulated}),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    sig_preview = None
    if is_simulated:
        sim_payment_id = f"sim_pay_{payment.id}_{secrets.token_hex(4)}"
        sig_preview = f"{sim_payment_id}|{_compute_hmac_signature(rp_order_id, sim_payment_id, settings.SECRET_KEY)}"

    return {
        "payment_id": payment.id,
        "order_id": order.id,
        "order_number": order.order_number,
        "amount": payment.amount,
        "amount_paise": amount_paise,
        "currency": payment.currency,
        "mode": provider.value,
        "is_simulated": is_simulated,
        "razorpay_key_id": settings.RAZORPAY_KEY_ID if not is_simulated else None,
        "razorpay_order_id": rp_order_id,
        "idempotency_key": idem_key,
        "simulation_signature_preview": sig_preview,
        "disclaimer": disclaimer,
    }


def verify_and_confirm_payment(
    db: Session,
    order: Order,
    student_id: int,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    simulate_outcome: str | None = "success",
) -> Order:
    settings = get_settings()

    if order.student_id != student_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this order.")

    with _INVENTORY_LOCK:
        locked_order = lock_order_row(db, order.id)
        if not locked_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

        dialect = db.bind.dialect.name if db.bind else "sqlite"
        pq = db.query(Payment).filter(
            Payment.order_id == locked_order.id,
            Payment.razorpay_order_id == razorpay_order_id,
        )
        if dialect == "postgresql":
            pq = pq.with_for_update()
        payment = pq.first()
        if not payment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Matching payment initiation record not found.")

        # Duplicate callback idempotency protection
        if payment.status == PaymentStatus.SUCCESSFUL:
            if payment.razorpay_payment_id == razorpay_payment_id:
                return locked_order
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate payment callback detected: this order is already paid.",
            )

        # Reject payment callbacks on already-cancelled orders
        if locked_order.status == OrderStatus.CANCELLED:
            if payment.status == PaymentStatus.PENDING:
                payment.status = PaymentStatus.FAILED
                payment.failure_reason = "Payment rejected: order was already cancelled."
                db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Payment rejected: order has already been cancelled.",
            )

        # Check if razorpay_payment_id was already used elsewhere
        duplicate_pid = (
            db.query(Payment)
            .filter(Payment.razorpay_payment_id == razorpay_payment_id, Payment.id != payment.id)
            .first()
        )
        if duplicate_pid:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate payment ID rejected.")

        if payment.provider == PaymentProvider.SIMULATED_ACADEMIC:
            if simulate_outcome in ("failed", "cancelled"):
                now = datetime.now(timezone.utc)
                prev_status = locked_order.status.value
                upd = db.execute(
                    text(
                        "UPDATE orders SET status = :cancelled, updated_at = :now "
                        "WHERE id = :oid AND status = :awaiting"
                    ),
                    {
                        "cancelled": OrderStatus.CANCELLED.value,
                        "now": now,
                        "oid": locked_order.id,
                        "awaiting": OrderStatus.AWAITING_PAYMENT.value,
                    },
                )
                if upd.rowcount == 0:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Order state changed concurrently during payment failure.",
                    )
                payment.status = PaymentStatus.FAILED
                payment.failure_reason = f"Simulated payment {simulate_outcome} by test workflow."
                release_reservation_for_order(
                    db,
                    order=locked_order,
                    reason=payment.failure_reason,
                    performed_by_user_id=student_id,
                )
                db.add(
                    OrderStatusHistory(
                        order_id=locked_order.id,
                        from_status=prev_status,
                        to_status=OrderStatus.CANCELLED.value,
                        changed_by_user_id=student_id,
                        note=payment.failure_reason,
                    )
                )
                db.commit()
                raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=payment.failure_reason)

            expected_sig = _compute_hmac_signature(razorpay_order_id, razorpay_payment_id, settings.SECRET_KEY)
            if not hmac.compare_digest(expected_sig, razorpay_signature):
                payment.status = PaymentStatus.FAILED
                payment.failure_reason = "Invalid simulated payment HMAC signature."
                db.commit()
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=payment.failure_reason)
        else:
            try:
                client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
                client.utility.verify_payment_signature(
                    {
                        "razorpay_order_id": razorpay_order_id,
                        "razorpay_payment_id": razorpay_payment_id,
                        "razorpay_signature": razorpay_signature,
                    }
                )
            except Exception:
                payment.status = PaymentStatus.FAILED
                payment.failure_reason = "Razorpay backend signature verification failed."
                db.commit()
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=payment.failure_reason)

        if locked_order.status != OrderStatus.AWAITING_PAYMENT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Order in status '{locked_order.status.value}' cannot be confirmed.",
            )

        # Atomic confirmation: confirm reservation first, then conditionally transition Order -> Paid
        now = datetime.now(timezone.utc)
        confirm_reservation_for_order(db, order=locked_order, student_user_id=student_id)

        upd = db.execute(
            text(
                "UPDATE orders SET status = :paid, confirmed_at = :now, updated_at = :now "
                "WHERE id = :oid AND status = :awaiting"
            ),
            {
                "paid": OrderStatus.PAID.value,
                "now": now,
                "oid": locked_order.id,
                "awaiting": OrderStatus.AWAITING_PAYMENT.value,
            },
        )
        if upd.rowcount == 0:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order state changed concurrently before payment confirmation could commit.",
            )

        db.expire(locked_order)
        locked_order = db.get(Order, locked_order.id)

        payment.status = PaymentStatus.SUCCESSFUL
        payment.razorpay_payment_id = razorpay_payment_id
        payment.razorpay_signature = razorpay_signature

        issue_qr_token_for_order(db, locked_order)
        pickup_token, pickup_lane = assign_pickup_token_to_order(db, locked_order)
        db.add(
            OrderStatusHistory(
                order_id=locked_order.id,
                from_status=OrderStatus.AWAITING_PAYMENT.value,
                to_status=OrderStatus.PAID.value,
                changed_by_user_id=student_id,
                note=f"Payment verified ({payment.provider.value}); assigned Token {pickup_token} -> Rack {pickup_lane}",
            )
        )
        db.commit()
        db.expire_all()
        return db.get(Order, locked_order.id)


def record_payment_failure(
    db: Session,
    order: Order,
    student_id: int,
    razorpay_order_id: str | None,
    reason: str,
) -> Order:
    if order.student_id != student_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this order.")

    with _INVENTORY_LOCK:
        locked_order = lock_order_row(db, order.id)
        if not locked_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

        if locked_order.status not in (OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot mark an already confirmed order as payment-failed.",
            )

        payment = None
        if razorpay_order_id:
            payment = (
                db.query(Payment)
                .filter(Payment.order_id == locked_order.id, Payment.razorpay_order_id == razorpay_order_id)
                .first()
            )
        if not payment and locked_order.payments:
            payment = locked_order.payments[-1]

        if payment and payment.status != PaymentStatus.SUCCESSFUL:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = reason[:255]

        if locked_order.status == OrderStatus.AWAITING_PAYMENT:
            now = datetime.now(timezone.utc)
            upd = db.execute(
                text(
                    "UPDATE orders SET status = :cancelled, updated_at = :now "
                    "WHERE id = :oid AND status = :awaiting"
                ),
                {
                    "cancelled": OrderStatus.CANCELLED.value,
                    "now": now,
                    "oid": locked_order.id,
                    "awaiting": OrderStatus.AWAITING_PAYMENT.value,
                },
            )
            if upd.rowcount == 1:
                release_reservation_for_order(
                    db,
                    order=locked_order,
                    reason=f"Payment failed/cancelled: {reason[:100]}",
                    performed_by_user_id=student_id,
                )
                db.add(
                    OrderStatusHistory(
                        order_id=locked_order.id,
                        from_status=OrderStatus.AWAITING_PAYMENT.value,
                        to_status=OrderStatus.CANCELLED.value,
                        changed_by_user_id=student_id,
                        note=f"Payment failed/cancelled: {reason[:180]}",
                    )
                )
            else:
                db.rollback()
                reloaded = lock_order_row(db, order.id)
                if not reloaded or reloaded.status != OrderStatus.CANCELLED:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Cannot mark an already confirmed order as payment-failed.",
                    )
                return reloaded

        db.commit()
        db.expire_all()
        return db.get(Order, locked_order.id)
