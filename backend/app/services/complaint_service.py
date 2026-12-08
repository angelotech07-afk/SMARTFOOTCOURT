from datetime import datetime, timezone
import secrets
from typing import Iterable, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.complaint import (
    Complaint,
    ComplaintHistory,
    ComplaintMessage,
    StudentFeedback,
    UserNotification,
)
from app.models.enums import ComplaintStatus, UserRole
from app.models.order import Order
from app.models.user import User
from app.schemas.complaint import (
    ComplaintHistoryOut,
    ComplaintMessageOut,
    ComplaintOut,
    FeedbackOut,
)


def generate_complaint_code() -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d")
    suffix = secrets.token_hex(2).upper()
    return f"CMP-{stamp}-{suffix}"


def verify_student_order(db: Session, student_id: int, order_id: Optional[int]) -> Optional[Order]:
    if order_id is None:
        return None
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Related order was not found.",
        )
    if order.student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only link complaints or feedback to your own orders.",
        )
    return order


def assert_complaint_access(complaint: Complaint, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.STUDENT and complaint.student_id == user.id:
        return
    if user.role == UserRole.STAFF and complaint.assigned_staff_id == user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this complaint.",
    )


def load_complaint_with_relations(db: Session, complaint_id: int) -> Optional[Complaint]:
    return (
        db.query(Complaint)
        .options(
            joinedload(Complaint.student).joinedload(User.student_profile),
            joinedload(Complaint.assigned_staff).joinedload(User.staff_profile),
            joinedload(Complaint.order),
            joinedload(Complaint.messages).joinedload(ComplaintMessage.sender),
            joinedload(Complaint.history).joinedload(ComplaintHistory.actor),
        )
        .filter(Complaint.id == complaint_id)
        .first()
    )


def serialize_complaint(complaint: Complaint) -> dict:
    out = ComplaintOut.model_validate(complaint).model_dump(mode="json")
    out["student_name"] = complaint.student.full_name if complaint.student else None
    out["student_email"] = complaint.student.email if complaint.student else None
    out["student_roll_number"] = (
        complaint.student.student_profile.roll_number
        if complaint.student and complaint.student.student_profile
        else None
    )
    out["order_number"] = complaint.order.order_number if complaint.order else None
    out["assigned_staff_name"] = complaint.assigned_staff.full_name if complaint.assigned_staff else None
    out["assigned_staff_counter"] = (
        complaint.assigned_staff.staff_profile.counter_name
        if complaint.assigned_staff and complaint.assigned_staff.staff_profile
        else None
    )

    msg_list: List[dict] = []
    for msg in complaint.messages:
        m_dict = ComplaintMessageOut.model_validate(msg).model_dump(mode="json")
        m_dict["sender_name"] = msg.sender.full_name if msg.sender else None
        msg_list.append(m_dict)
    out["messages"] = msg_list

    hist_list: List[dict] = []
    for h in complaint.history:
        h_dict = ComplaintHistoryOut.model_validate(h).model_dump(mode="json")
        h_dict["actor_name"] = h.actor.full_name if h.actor else "System"
        h_dict["actor_role"] = h.actor.role.value if h.actor else None
        hist_list.append(h_dict)
    out["history"] = hist_list
    return out


def serialize_feedback(fb: StudentFeedback) -> dict:
    out = FeedbackOut.model_validate(fb).model_dump(mode="json")
    out["student_name"] = fb.student.full_name if fb.student else None
    out["student_roll_number"] = (
        fb.student.student_profile.roll_number
        if fb.student and fb.student.student_profile
        else None
    )
    out["order_number"] = fb.order.order_number if fb.order else None
    return out


def record_history(
    db: Session,
    complaint_id: int,
    actor_id: Optional[int],
    action_type: str,
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    note: Optional[str] = None,
) -> None:
    db.add(
        ComplaintHistory(
            complaint_id=complaint_id,
            actor_id=actor_id,
            action_type=action_type,
            from_status=from_status,
            to_status=to_status,
            note=note,
        )
    )


def create_notifications(
    db: Session,
    user_ids: Iterable[int],
    complaint_id: Optional[int],
    title: str,
    message: str,
    link_path: str,
) -> None:
    seen = set()
    for uid in user_ids:
        if uid and uid not in seen:
            seen.add(uid)
            db.add(
                UserNotification(
                    user_id=uid,
                    complaint_id=complaint_id,
                    title=title,
                    message=message,
                    link_path=link_path,
                    is_read=False,
                )
            )


def get_active_admin_ids(db: Session) -> List[int]:
    rows = db.query(User.id).filter(User.role == UserRole.ADMIN, User.is_active.is_(True)).all()
    return [r[0] for r in rows]


def apply_status_resolution_timestamps(complaint: Complaint, new_status: ComplaintStatus) -> None:
    if new_status == ComplaintStatus.RESOLVED and complaint.resolved_at is None:
        complaint.resolved_at = datetime.now(timezone.utc)
    elif new_status != ComplaintStatus.RESOLVED:
        complaint.resolved_at = None
