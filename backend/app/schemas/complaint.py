from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ComplaintCategory, ComplaintStatus, UserRole


class ComplaintCreate(BaseModel):
    category: ComplaintCategory
    order_id: Optional[int] = Field(default=None, ge=1)
    subject: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=10, max_length=3000)
    attachment_url: Optional[str] = Field(default=None, max_length=500)


class ComplaintMessageCreate(BaseModel):
    message: str = Field(min_length=2, max_length=2000)


class ComplaintAdminManage(BaseModel):
    status: Optional[ComplaintStatus] = None
    assigned_staff_id: Optional[int] = Field(default=None, ge=1)
    unassign_staff: bool = False
    admin_response: Optional[str] = Field(default=None, max_length=3000)
    resolution_notes: Optional[str] = Field(default=None, max_length=3000)


class ComplaintStaffUpdate(BaseModel):
    status: ComplaintStatus
    resolution_notes: Optional[str] = Field(default=None, max_length=3000)


class ComplaintMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    complaint_id: int
    sender_id: int
    sender_name: Optional[str] = None
    sender_role: UserRole
    message: str
    created_at: datetime


class ComplaintHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    complaint_id: int
    actor_id: Optional[int] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    action_type: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime


class ComplaintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    complaint_code: str
    student_id: int
    student_name: Optional[str] = None
    student_email: Optional[str] = None
    student_roll_number: Optional[str] = None
    order_id: Optional[int] = None
    order_number: Optional[str] = None
    assigned_staff_id: Optional[int] = None
    assigned_staff_name: Optional[str] = None
    assigned_staff_counter: Optional[str] = None
    category: ComplaintCategory
    subject: str
    description: str
    attachment_url: Optional[str] = None
    status: ComplaintStatus
    admin_response: Optional[str] = None
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    messages: List[ComplaintMessageOut] = []
    history: List[ComplaintHistoryOut] = []


class CategoryCountItem(BaseModel):
    category: str
    count: int


class ComplaintAnalyticsOut(BaseModel):
    total_complaints: int
    pending_complaints: int
    resolved_complaints: int
    rejected_complaints: int
    status_breakdown: Dict[str, int]
    category_breakdown: List[CategoryCountItem]
    most_common_category: Optional[str] = None
    total_feedbacks: int
    average_overall_rating: float
    average_food_quality_rating: float
    average_service_speed_rating: float


class FeedbackCreate(BaseModel):
    order_id: Optional[int] = Field(default=None, ge=1)
    category: str = Field(default="General Experience", min_length=2, max_length=80)
    overall_rating: int = Field(ge=1, le=5)
    food_quality_rating: int = Field(ge=1, le=5)
    service_speed_rating: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=2000)


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: int
    student_name: Optional[str] = None
    student_roll_number: Optional[str] = None
    order_id: Optional[int] = None
    order_number: Optional[str] = None
    category: str
    overall_rating: int
    food_quality_rating: int
    service_speed_rating: int
    comment: Optional[str] = None
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    complaint_id: Optional[int] = None
    title: str
    message: str
    link_path: Optional[str] = None
    is_read: bool
    created_at: datetime


class NotificationListOut(BaseModel):
    unread_count: int
    items: List[NotificationOut]
