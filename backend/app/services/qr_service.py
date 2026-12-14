import base64
from datetime import datetime, timedelta, timezone
import io
import json
import secrets
from typing import Tuple

import qrcode
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import sign_qr_payload, verify_qr_signature
from app.models.enums import COLLECTED_ORDER_STATUSES, OrderStatus, PaymentStatus
from app.models.order import Order, QRToken


def _generate_token_code() -> str:
    part1 = secrets.token_hex(2).upper()
    part2 = secrets.token_hex(2).upper()
    return f"TK-{part1}-{part2}"


def generate_qr_image_base64(payload_str: str) -> str:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(payload_str)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def issue_qr_token_for_order(db: Session, order: Order) -> QRToken:
    """Create (or return existing) signed QR token after payment is verified."""
    if order.qr_token is not None:
        return order.qr_token

    settings = get_settings()
    token_code = _generate_token_code()
    while db.query(QRToken).filter(QRToken.token_code == token_code).first() is not None:
        token_code = _generate_token_code()

    signature = sign_qr_payload(token_code, order.id, order.order_number)
    # QR payload deliberately excludes sensitive student PII (no email/phone/roll number)
    qr_payload = json.dumps(
        {
            "t": token_code,
            "o": order.order_number,
            "s": signature,
        },
        separators=(",", ":"),
    )
    qr_image_base64 = generate_qr_image_base64(qr_payload)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.QR_EXPIRY_HOURS)

    qr_token = QRToken(
        order_id=order.id,
        token_code=token_code,
        qr_signature=signature,
        qr_image_base64=qr_image_base64,
        is_used=False,
        expires_at=expires_at,
    )
    db.add(qr_token)
    db.flush()
    return qr_token


def verify_qr_or_token(
    db: Session,
    qr_payload: str | None,
    token_code: str | None,
) -> Tuple[bool, str, Order | None, QRToken | None]:
    """Validate a scanned QR JSON payload or manual token code."""
    parsed_token = (token_code or "").strip().upper() or None
    parsed_sig = None
    parsed_order_no = None

    if qr_payload:
        raw = qr_payload.strip()
        if raw.startswith("{"):
            try:
                data = json.loads(raw)
                parsed_token = str(data.get("t", "")).strip().upper()
                parsed_order_no = str(data.get("o", "")).strip()
                parsed_sig = str(data.get("s", "")).strip()
            except json.JSONDecodeError:
                return False, "Malformed QR code payload.", None, None
        else:
            parsed_token = raw.upper()

    if not parsed_token:
        return False, "No QR payload or token code provided.", None, None

    qr_record = db.query(QRToken).filter(QRToken.token_code == parsed_token).first()
    if not qr_record:
        return False, f"Invalid token '{parsed_token}'. Order token not found.", None, None

    order = db.get(Order, qr_record.order_id)
    if not order:
        return False, "Associated order record not found.", None, qr_record

    if parsed_order_no and parsed_order_no != order.order_number:
        return False, "QR order number mismatch. Possible tampered QR code.", order, qr_record

    if parsed_sig:
        if not verify_qr_signature(qr_record.token_code, order.id, order.order_number, parsed_sig):
            return False, "Invalid QR cryptographic signature.", order, qr_record
    else:
        # Even for manual token entry, verify stored record signature integrity
        if not verify_qr_signature(qr_record.token_code, order.id, order.order_number, qr_record.qr_signature):
            return False, "Stored token signature integrity check failed.", order, qr_record

    if qr_record.is_used or order.status in COLLECTED_ORDER_STATUSES or order.collected_at is not None:
        return (
            False,
            "This order has already been collected. QR token expired.",
            order,
            qr_record,
        )

    now = datetime.now(timezone.utc)
    expires_at = qr_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if now > expires_at:
        return False, "This order QR token has expired.", order, qr_record

    has_paid = any(p.status == PaymentStatus.SUCCESSFUL for p in order.payments)
    if not has_paid or order.status == OrderStatus.AWAITING_PAYMENT:
        return False, "Payment is not verified for this order.", order, qr_record

    if order.status == OrderStatus.CANCELLED:
        return False, "Order was cancelled and cannot be collected.", order, qr_record

    if order.status == OrderStatus.CANCELLATION_PENDING:
        return False, "Order cancellation and refund are currently in progress.", order, qr_record

    rack_label = order.pickup_rack or (f"Rack {order.pickup_lane}" if order.pickup_lane else "Counter")
    tok_label = order.pickup_token or qr_record.token_code
    return True, f"QR verified! Token {tok_label} at {rack_label} is valid for physical handover.", order, qr_record
