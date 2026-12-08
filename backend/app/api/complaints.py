from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from PIL import Image
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import get_current_user, require_admin, require_staff, require_student
from app.database.session import get_db
from app.models.complaint import (
    Complaint,
    ComplaintHistory,
    ComplaintMessage,
    StudentFeedback,
    UserNotification,
)
from app.models.enums import ComplaintCategory, ComplaintStatus, UserRole
from app.models.order import Order
from app.models.user import User
from app.schemas.complaint import (
    CategoryCountItem,
    ComplaintAdminManage,
    ComplaintAnalyticsOut,
    ComplaintCreate,
    ComplaintMessageCreate,
    ComplaintOut,
    ComplaintStaffUpdate,
    FeedbackCreate,
    FeedbackOut,
    NotificationListOut,
    NotificationOut,
)
from app.services.complaint_service import (
    apply_status_resolution_timestamps,
    assert_complaint_access,
    create_notifications,
    generate_complaint_code,
    get_active_admin_ids,
    load_complaint_with_relations,
    record_history,
    serialize_complaint,
    serialize_feedback,
    verify_student_order,
)
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["Complaints, Feedback & Notifications"])

ALLOWED_ATTACHMENT_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}
PENDING_STATUSES = {
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.UNDER_REVIEW,
    ComplaintStatus.IN_PROGRESS,
}


@router.post("/api/complaints/upload-attachment")
async def upload_complaint_attachment(
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
):
    settings = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_ATTACHMENT_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Only JPG, JPEG, PNG, and WEBP attachments are allowed.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Attachment exceeds maximum size of {settings.MAX_UPLOAD_MB} MB.",
        )

    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
        with Image.open(BytesIO(content)) as img_fmt:
            if img_fmt.format not in ALLOWED_PIL_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid image file contents.",
                )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file could not be verified as a valid image.",
        )

    upload_dir = settings.resolved_upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"cmp_{secrets.token_hex(8)}{ext}"
    (upload_dir / safe_name).write_bytes(content)

    return {"attachment_url": f"/static/uploads/{safe_name}", "filename": safe_name}


@router.post("/api/complaints", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def create_complaint(
    payload: ComplaintCreate,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    verify_student_order(db, current_user.id, payload.order_id)

    attachment_url = payload.attachment_url.strip() if payload.attachment_url else None
    if attachment_url and not attachment_url.startswith("/static/uploads/cmp_"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid attachment reference.",
        )

    code = generate_complaint_code()
    while db.query(Complaint).filter(Complaint.complaint_code == code).first() is not None:
        code = generate_complaint_code()

    complaint = Complaint(
        complaint_code=code,
        student_id=current_user.id,
        order_id=payload.order_id,
        category=payload.category,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        attachment_url=attachment_url,
        status=ComplaintStatus.SUBMITTED,
    )
    db.add(complaint)
    db.flush()

    record_history(
        db,
        complaint.id,
        actor_id=current_user.id,
        action_type="SUBMITTED",
        from_status=None,
        to_status=ComplaintStatus.SUBMITTED.value,
        note=f"Complaint submitted under '{payload.category.value}' by {current_user.full_name}.",
    )

    admin_ids = get_active_admin_ids(db)
    create_notifications(
        db,
        admin_ids,
        complaint_id=complaint.id,
        title=f"New Complaint {code}",
        message=f"{current_user.full_name} reported '{complaint.subject}' ({payload.category.value}).",
        link_path="/admin/complaints",
    )

    db.commit()
    loaded = load_complaint_with_relations(db, complaint.id)
    serialized = serialize_complaint(loaded)
    await ws_manager.notify_complaint_event(
        current_user.id,
        "complaint_submitted",
        serialized,
        f"New complaint {code} submitted.",
    )
    return serialized


@router.get("/api/complaints/my", response_model=List[ComplaintOut])
def list_my_complaints(
    status_filter: Optional[ComplaintStatus] = Query(default=None, alias="status"),
    category: Optional[ComplaintCategory] = Query(default=None),
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.student).joinedload(User.student_profile),
            joinedload(Complaint.assigned_staff).joinedload(User.staff_profile),
            joinedload(Complaint.order),
            joinedload(Complaint.messages).joinedload(ComplaintMessage.sender),
            joinedload(Complaint.history).joinedload(ComplaintHistory.actor),
        )
        .filter(Complaint.student_id == current_user.id)
    )
    if status_filter is not None:
        q = q.filter(Complaint.status == status_filter)
    if category is not None:
        q = q.filter(Complaint.category == category)

    rows = q.order_by(Complaint.created_at.desc()).all()
    return [serialize_complaint(c) for c in rows]


@router.get("/api/complaints/assigned", response_model=List[ComplaintOut])
def list_assigned_complaints(
    status_filter: Optional[ComplaintStatus] = Query(default=None, alias="status"),
    current_user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Complaint)
        .options(
            joinedload(Complaint.student).joinedload(User.student_profile),
            joinedload(Complaint.assigned_staff).joinedload(User.staff_profile),
            joinedload(Complaint.order),
            joinedload(Complaint.messages).joinedload(ComplaintMessage.sender),
            joinedload(Complaint.history).joinedload(ComplaintHistory.actor),
        )
        .filter(Complaint.assigned_staff_id == current_user.id)
    )
    if status_filter is not None:
        q = q.filter(Complaint.status == status_filter)
    rows = q.order_by(Complaint.updated_at.desc()).all()
    return [serialize_complaint(c) for c in rows]


@router.get("/api/complaints/admin/all", response_model=List[ComplaintOut])
def admin_list_complaints(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[ComplaintStatus] = Query(default=None, alias="status"),
    category: Optional[ComplaintCategory] = Query(default=None),
    assigned_staff_id: Optional[int] = Query(default=None, ge=1),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Complaint)
        .outerjoin(User, Complaint.student_id == User.id)
        .outerjoin(Order, Complaint.order_id == Order.id)
        .options(
            joinedload(Complaint.student).joinedload(User.student_profile),
            joinedload(Complaint.assigned_staff).joinedload(User.staff_profile),
            joinedload(Complaint.order),
            joinedload(Complaint.messages).joinedload(ComplaintMessage.sender),
            joinedload(Complaint.history).joinedload(ComplaintHistory.actor),
        )
    )

    if status_filter is not None:
        q = q.filter(Complaint.status == status_filter)
    if category is not None:
        q = q.filter(Complaint.category == category)
    if assigned_staff_id is not None:
        q = q.filter(Complaint.assigned_staff_id == assigned_staff_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Complaint.complaint_code.ilike(term),
                Complaint.subject.ilike(term),
                Complaint.description.ilike(term),
                User.full_name.ilike(term),
                Order.order_number.ilike(term),
            )
        )

    rows = q.order_by(Complaint.created_at.desc()).all()
    return [serialize_complaint(c) for c in rows]


@router.get("/api/complaints/admin/analytics", response_model=ComplaintAnalyticsOut)
def admin_complaint_analytics(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    complaints = db.query(Complaint).all()
    feedbacks = db.query(StudentFeedback).all()

    status_counts = {s.value: 0 for s in ComplaintStatus}
    cat_counts = {c.value: 0 for c in ComplaintCategory}

    for c in complaints:
        status_counts[c.status.value] = status_counts.get(c.status.value, 0) + 1
        cat_counts[c.category.value] = cat_counts.get(c.category.value, 0) + 1

    pending = sum(1 for c in complaints if c.status in PENDING_STATUSES)
    resolved = status_counts.get(ComplaintStatus.RESOLVED.value, 0)
    rejected = status_counts.get(ComplaintStatus.REJECTED.value, 0)

    cat_items = sorted(
        [CategoryCountItem(category=k, count=v) for k, v in cat_counts.items() if v > 0],
        key=lambda x: (-x.count, x.category),
    )
    most_common = cat_items[0].category if cat_items else None

    fb_count = len(feedbacks)
    avg_overall = round(sum(f.overall_rating for f in feedbacks) / fb_count, 2) if fb_count else 0.0
    avg_food = round(sum(f.food_quality_rating for f in feedbacks) / fb_count, 2) if fb_count else 0.0
    avg_service = round(sum(f.service_speed_rating for f in feedbacks) / fb_count, 2) if fb_count else 0.0

    return ComplaintAnalyticsOut(
        total_complaints=len(complaints),
        pending_complaints=pending,
        resolved_complaints=resolved,
        rejected_complaints=rejected,
        status_breakdown=status_counts,
        category_breakdown=cat_items,
        most_common_category=most_common,
        total_feedbacks=fb_count,
        average_overall_rating=avg_overall,
        average_food_quality_rating=avg_food,
        average_service_speed_rating=avg_service,
    )


@router.get("/api/complaints/{complaint_id}", response_model=ComplaintOut)
def get_complaint_detail(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = load_complaint_with_relations(db, complaint_id)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    assert_complaint_access(complaint, current_user)
    return serialize_complaint(complaint)


@router.post("/api/complaints/{complaint_id}/messages", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def add_complaint_message(
    complaint_id: int,
    payload: ComplaintMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = load_complaint_with_relations(db, complaint_id)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    assert_complaint_access(complaint, current_user)

    clean_msg = payload.message.strip()
    db.add(
        ComplaintMessage(
            complaint_id=complaint.id,
            sender_id=current_user.id,
            sender_role=current_user.role,
            message=clean_msg,
        )
    )
    complaint.updated_at = datetime.now(timezone.utc)

    record_history(
        db,
        complaint.id,
        actor_id=current_user.id,
        action_type="FOLLOW_UP_MESSAGE",
        from_status=complaint.status.value,
        to_status=complaint.status.value,
        note=f"{current_user.full_name} ({current_user.role.value}) posted a message: {clean_msg[:120]}",
    )

    if current_user.role == UserRole.STUDENT:
        targets = get_active_admin_ids(db)
        create_notifications(
            db,
            targets,
            complaint_id=complaint.id,
            title=f"Follow-up on {complaint.complaint_code}",
            message=f"{current_user.full_name} replied: {clean_msg[:120]}",
            link_path="/admin/complaints",
        )
        if complaint.assigned_staff_id:
            create_notifications(
                db,
                [complaint.assigned_staff_id],
                complaint_id=complaint.id,
                title=f"Student Follow-up ({complaint.complaint_code})",
                message=f"{current_user.full_name} replied: {clean_msg[:120]}",
                link_path="/staff/complaints",
            )
    else:
        create_notifications(
            db,
            [complaint.student_id],
            complaint_id=complaint.id,
            title=f"New Reply on {complaint.complaint_code}",
            message=f"{current_user.full_name} responded: {clean_msg[:120]}",
            link_path="/student/complaints",
        )

    db.commit()
    refreshed = load_complaint_with_relations(db, complaint.id)
    serialized = serialize_complaint(refreshed)
    await ws_manager.notify_complaint_event(
        complaint.student_id,
        "complaint_message",
        serialized,
        f"New message on complaint {complaint.complaint_code}",
    )
    return serialized


@router.patch("/api/complaints/{complaint_id}/admin-manage", response_model=ComplaintOut)
async def admin_manage_complaint(
    complaint_id: int,
    payload: ComplaintAdminManage,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    complaint = load_complaint_with_relations(db, complaint_id)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")

    old_status = complaint.status
    old_staff_id = complaint.assigned_staff_id
    student_notify_parts: List[str] = []

    if payload.unassign_staff:
        if complaint.assigned_staff_id is not None:
            prev_name = complaint.assigned_staff.full_name if complaint.assigned_staff else str(old_staff_id)
            complaint.assigned_staff_id = None
            record_history(
                db,
                complaint.id,
                actor_id=admin_user.id,
                action_type="STAFF_UNASSIGNED",
                from_status=old_status.value,
                to_status=old_status.value,
                note=f"Unassigned {prev_name}.",
            )
    elif payload.assigned_staff_id is not None and payload.assigned_staff_id != old_staff_id:
        staff_user = db.get(User, payload.assigned_staff_id)
        if not staff_user or staff_user.role != UserRole.STAFF:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned user must be an active canteen staff account.",
            )
        complaint.assigned_staff_id = staff_user.id
        record_history(
            db,
            complaint.id,
            actor_id=admin_user.id,
            action_type="STAFF_ASSIGNED",
            from_status=old_status.value,
            to_status=old_status.value,
            note=f"Assigned to staff member {staff_user.full_name}.",
        )
        create_notifications(
            db,
            [staff_user.id],
            complaint_id=complaint.id,
            title=f"Complaint Assigned: {complaint.complaint_code}",
            message=f"You have been assigned to handle '{complaint.subject}' ({complaint.category.value}).",
            link_path="/staff/complaints",
        )

    if payload.status is not None and payload.status != old_status:
        complaint.status = payload.status
        apply_status_resolution_timestamps(complaint, payload.status)
        record_history(
            db,
            complaint.id,
            actor_id=admin_user.id,
            action_type="STATUS_CHANGED",
            from_status=old_status.value,
            to_status=payload.status.value,
            note=f"Status updated from {old_status.value} to {payload.status.value} by {admin_user.full_name}.",
        )
        student_notify_parts.append(f"Status changed to {payload.status.value}")

    if payload.admin_response is not None:
        cleaned_resp = payload.admin_response.strip() or None
        if cleaned_resp != complaint.admin_response:
            complaint.admin_response = cleaned_resp
            record_history(
                db,
                complaint.id,
                actor_id=admin_user.id,
                action_type="ADMIN_RESPONSE",
                from_status=complaint.status.value,
                to_status=complaint.status.value,
                note=f"Admin response updated: {(cleaned_resp or '')[:140]}",
            )
            if cleaned_resp:
                student_notify_parts.append("Admin response added")

    if payload.resolution_notes is not None:
        cleaned_res = payload.resolution_notes.strip() or None
        if cleaned_res != complaint.resolution_notes:
            complaint.resolution_notes = cleaned_res
            record_history(
                db,
                complaint.id,
                actor_id=admin_user.id,
                action_type="RESOLUTION_NOTES",
                from_status=complaint.status.value,
                to_status=complaint.status.value,
                note=f"Resolution notes updated: {(cleaned_res or '')[:140]}",
            )
            if cleaned_res:
                student_notify_parts.append("Resolution details updated")

    if student_notify_parts:
        create_notifications(
            db,
            [complaint.student_id],
            complaint_id=complaint.id,
            title=f"Complaint {complaint.complaint_code} Updated",
            message="; ".join(student_notify_parts) + ".",
            link_path="/student/complaints",
        )

    db.commit()
    refreshed = load_complaint_with_relations(db, complaint.id)
    serialized = serialize_complaint(refreshed)
    await ws_manager.notify_complaint_event(
        complaint.student_id,
        "complaint_updated",
        serialized,
        f"Complaint {complaint.complaint_code}: {complaint.status.value}",
    )
    return serialized


@router.patch("/api/complaints/{complaint_id}/staff-update", response_model=ComplaintOut)
async def staff_update_assigned_complaint(
    complaint_id: int,
    payload: ComplaintStaffUpdate,
    staff_user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    complaint = load_complaint_with_relations(db, complaint_id)
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    if complaint.assigned_staff_id != staff_user.id and staff_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned staff member or an admin can update this complaint.",
        )

    if payload.status not in (ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned staff can update status to IN_PROGRESS or RESOLVED.",
        )

    old_status = complaint.status
    complaint.status = payload.status
    apply_status_resolution_timestamps(complaint, payload.status)

    if payload.resolution_notes is not None:
        complaint.resolution_notes = payload.resolution_notes.strip() or None

    record_history(
        db,
        complaint.id,
        actor_id=staff_user.id,
        action_type="STAFF_UPDATE",
        from_status=old_status.value,
        to_status=payload.status.value,
        note=(
            f"Staff member {staff_user.full_name} set status to {payload.status.value}."
            + (f" Notes: {complaint.resolution_notes[:120]}" if complaint.resolution_notes else "")
        ),
    )

    create_notifications(
        db,
        [complaint.student_id],
        complaint_id=complaint.id,
        title=f"Complaint {complaint.complaint_code} {payload.status.value}",
        message=f"Assigned staff ({staff_user.full_name}) updated status to {payload.status.value}.",
        link_path="/student/complaints",
    )
    create_notifications(
        db,
        get_active_admin_ids(db),
        complaint_id=complaint.id,
        title=f"Staff Updated {complaint.complaint_code}",
        message=f"{staff_user.full_name} updated status to {payload.status.value}.",
        link_path="/admin/complaints",
    )

    db.commit()
    refreshed = load_complaint_with_relations(db, complaint.id)
    serialized = serialize_complaint(refreshed)
    await ws_manager.notify_complaint_event(
        complaint.student_id,
        "complaint_updated",
        serialized,
        f"Complaint {complaint.complaint_code} updated to {payload.status.value}",
    )
    return serialized


# ------------------- General Student Feedback & Ratings -------------------


@router.post("/api/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreate,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    verify_student_order(db, current_user.id, payload.order_id)

    fb = StudentFeedback(
        student_id=current_user.id,
        order_id=payload.order_id,
        category=payload.category.strip(),
        overall_rating=payload.overall_rating,
        food_quality_rating=payload.food_quality_rating,
        service_speed_rating=payload.service_speed_rating,
        comment=payload.comment.strip() if payload.comment else None,
    )
    db.add(fb)
    db.commit()
    loaded = (
        db.query(StudentFeedback)
        .options(
            joinedload(StudentFeedback.student).joinedload(User.student_profile),
            joinedload(StudentFeedback.order),
        )
        .filter(StudentFeedback.id == fb.id)
        .first()
    )
    return serialize_feedback(loaded)


@router.get("/api/feedback/my", response_model=List[FeedbackOut])
def list_my_feedback(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(StudentFeedback)
        .options(
            joinedload(StudentFeedback.student).joinedload(User.student_profile),
            joinedload(StudentFeedback.order),
        )
        .filter(StudentFeedback.student_id == current_user.id)
        .order_by(StudentFeedback.created_at.desc())
        .all()
    )
    return [serialize_feedback(r) for r in rows]


@router.get("/api/feedback/admin/all", response_model=List[FeedbackOut])
def admin_list_feedback(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(StudentFeedback)
        .options(
            joinedload(StudentFeedback.student).joinedload(User.student_profile),
            joinedload(StudentFeedback.order),
        )
        .order_by(StudentFeedback.created_at.desc())
        .all()
    )
    return [serialize_feedback(r) for r in rows]


# ------------------- User Notifications -------------------


@router.get("/api/notifications/my", response_model=NotificationListOut)
def list_my_notifications(
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(UserNotification)
        .filter(UserNotification.user_id == current_user.id)
        .order_by(UserNotification.created_at.desc())
        .limit(limit)
        .all()
    )
    unread_count = (
        db.query(UserNotification)
        .filter(UserNotification.user_id == current_user.id, UserNotification.is_read.is_(False))
        .count()
    )
    return NotificationListOut(
        unread_count=unread_count,
        items=[NotificationOut.model_validate(i) for i in items],
    )


@router.patch("/api/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(UserNotification, notification_id)
    if not notif or notif.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return NotificationOut.model_validate(notif)


@router.post("/api/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(UserNotification).filter(
        UserNotification.user_id == current_user.id,
        UserNotification.is_read.is_(False),
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read."}
