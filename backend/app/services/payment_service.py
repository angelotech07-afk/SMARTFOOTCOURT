from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import hmac
import json
import secrets
from typing import Dict, Any

import razorpay
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import OrderStatus, PaymentProvider, PaymentStatus
from app.models.menu import Inventory
from app.models.order import Order, OrderStatusHistory, Payment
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

    if order.status == OrderStatus.CANCELLED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled orders cannot be paid.")

    existing_success = next((p for p in order.payments if p.status == PaymentStatus.SUCCESSFUL), None)
    if existing_success:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment has already been completed for this order.",
        )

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

    payment = (
        db.query(Payment)
        .filter(Payment.order_id == order.id, Payment.razorpay_order_id == razorpay_order_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Matching payment initiation record not found.")

    # Duplicate callback idempotency protection
    if payment.status == PaymentStatus.SUCCESSFUL:
        if payment.razorpay_payment_id == razorpay_payment_id:
            return order
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate payment callback detected: this order is already paid.",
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
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = f"Simulated payment {simulate_outcome} by test workflow."
            order.status = OrderStatus.CANCELLED
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=OrderStatus.AWAITING_PAYMENT.value,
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

    # Atomic confirmation: mark payment Successful, decrement inventory, confirm order, issue QR
    now = datetime.now(timezone.utc)
    payment.status = PaymentStatus.SUCCESSFUL
    payment.razorpay_payment_id = razorpay_payment_id
    payment.razorpay_signature = razorpay_signature

    for item in order.items:
        inv = db.query(Inventory).filter(Inventory.food_item_id == item.food_item_id).first()
        if inv:
            if inv.current_stock < item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock for '{item.item_name_snapshot}'.",
                )
            inv.current_stock -= item.quantity

    prev_status = order.status.value
    order.status = OrderStatus.PAID
    order.confirmed_at = now
    issue_qr_token_for_order(db, order)
    pickup_token, pickup_lane = assign_pickup_token_to_order(db, order)
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=prev_status,
            to_status=OrderStatus.PAID.value,
            changed_by_user_id=student_id,
            note=f"Payment verified ({payment.provider.value}); assigned Token {pickup_token} -> Rack {pickup_lane}",
        )
    )
    db.commit()
    db.refresh(order)
    return order


def record_payment_failure(
    db: Session,
    order: Order,
    student_id: int,
    razorpay_order_id: str | None,
    reason: str,
) -> Order:
    if order.student_id != student_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this order.")

    if order.status not in (OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot mark an already confirmed order as payment-failed.",
        )

    payment = None
    if razorpay_order_id:
        payment = (
            db.query(Payment)
            .filter(Payment.order_id == order.id, Payment.razorpay_order_id == razorpay_order_id)
            .first()
        )
    if not payment and order.payments:
        payment = order.payments[-1]

    if payment and payment.status != PaymentStatus.SUCCESSFUL:
        payment.status = PaymentStatus.FAILED
        payment.failure_reason = reason[:255]

    if order.status != OrderStatus.CANCELLED:
        prev = order.status.value
        order.status = OrderStatus.CANCELLED
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status=OrderStatus.CANCELLED.value,
                changed_by_user_id=student_id,
                note=f"Payment failed/cancelled: {reason[:180]}",
            )
        )
    db.commit()
    db.refresh(order)
    return order
