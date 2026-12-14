from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OrderStatus, PackingStatus, PaymentProvider, PaymentStatus


class CartItemInput(BaseModel):
    food_item_id: int
    quantity: int = Field(ge=1, le=50)


class OrderCreateRequest(BaseModel):
    items: List[CartItemInput] = Field(min_length=1)
    notes: Optional[str] = Field(default=None, max_length=300)
    idempotency_key: Optional[str] = Field(default=None, max_length=100)


class PaidOrderCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by administrator", min_length=3, max_length=255)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    food_item_id: int
    item_name_snapshot: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    image_url: Optional[str] = None
    is_prepared: bool = False
    is_packed: bool = False
    storage_temp: str = "AMBIENT"


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_id: int
    provider: PaymentProvider
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    amount: Decimal
    currency: str
    status: PaymentStatus
    failure_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class QRTokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    token_code: str
    qr_signature: str
    qr_image_base64: str
    is_used: bool
    used_at: Optional[datetime] = None
    expires_at: datetime
    created_at: datetime


class OrderStatusHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    from_status: Optional[str] = None
    to_status: str
    note: Optional[str] = None
    created_at: datetime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_number: str
    student_id: int
    student_name: Optional[str] = None
    student_roll_number: Optional[str] = None
    status: OrderStatus
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    notes: Optional[str] = None
    is_sample_data: bool
    created_at: datetime
    updated_at: datetime
    confirmed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    pickup_token: Optional[str] = None
    pickup_lane: Optional[str] = None
    pickup_rack: Optional[str] = None
    packing_status: PackingStatus = PackingStatus.PENDING
    prepared_at: Optional[datetime] = None
    packed_at: Optional[datetime] = None
    packed_by_staff_id: Optional[int] = None
    packed_by_staff_name: Optional[str] = None
    collected_at: Optional[datetime] = None
    collected_by: Optional[int] = None
    collected_by_name: Optional[str] = None
    collection_confirmed_by: Optional[int] = None
    collection_confirmed_by_name: Optional[str] = None
    collection_confirmation_source: Optional[str] = None
    collection_method: Optional[str] = None
    items: List[OrderItemOut] = []
    payments: List[PaymentOut] = []
    qr_token: Optional[QRTokenOut] = None
    status_history: List[OrderStatusHistoryOut] = []


class PaymentInitiateRequest(BaseModel):
    order_id: int
    idempotency_key: Optional[str] = Field(default=None, max_length=100)


class PaymentInitiateResponse(BaseModel):
    payment_id: int
    order_id: int
    order_number: str
    amount: Decimal
    amount_paise: int
    currency: str
    mode: str  # "razorpay_test" or "simulated_academic"
    is_simulated: bool
    razorpay_key_id: Optional[str] = None
    razorpay_order_id: str
    idempotency_key: str
    simulation_signature_preview: Optional[str] = None
    disclaimer: str


class PaymentVerifyRequest(BaseModel):
    order_id: int
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    simulate_outcome: Optional[str] = Field(default="success")  # "success" | "failed" | "cancelled"


class PaymentFailRequest(BaseModel):
    order_id: int
    razorpay_order_id: Optional[str] = None
    reason: str = Field(default="Payment cancelled or failed by gateway", max_length=255)


class StaffStatusUpdateRequest(BaseModel):
    status: OrderStatus
    note: Optional[str] = Field(default=None, max_length=255)


class QRVerifyRequest(BaseModel):
    qr_payload: Optional[str] = None
    token_code: Optional[str] = None
    mark_completed: bool = True


class QRVerifyResponse(BaseModel):
    valid: bool
    message: str
    order: Optional[OrderOut] = None


class OrderItemChecklistUpdate(BaseModel):
    is_prepared: Optional[bool] = None
    is_packed: Optional[bool] = None


class PackOrderReadyRequest(BaseModel):
    pickup_rack: Optional[str] = Field(default=None, max_length=20)
    mark_all_items_verified: bool = False
    note: Optional[str] = Field(default=None, max_length=255)


class PickupCollectRequest(BaseModel):
    order_id: Optional[int] = Field(default=None, ge=1)
    pickup_token: Optional[str] = Field(default=None, max_length=30)
    qr_payload: Optional[str] = None
    token_code: Optional[str] = Field(default=None, max_length=40)
    collection_method: str = Field(default="TOKEN", pattern="^(TOKEN|QR)$")


class PickupLaneConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    lane_code: str
    display_name: str
    is_active: bool
    capacity_weight: int
    next_sequence_number: int
    rack_count: int
    updated_at: datetime


class LaneUpdateItem(BaseModel):
    lane_code: str = Field(pattern="^[ABCD]$")
    is_active: Optional[bool] = None
    capacity_weight: Optional[int] = Field(default=None, ge=1, le=10)
    rack_count: Optional[int] = Field(default=None, ge=1, le=20)


class AdminLanesUpdateRequest(BaseModel):
    active_lane_count: Optional[int] = Field(default=None, ge=1, le=4)
    lanes: Optional[List[LaneUpdateItem]] = None
