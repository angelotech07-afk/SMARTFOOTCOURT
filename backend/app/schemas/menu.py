from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import FoodType, StockMovementType


class CategoryBase(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: Optional[str] = None
    icon_name: Optional[str] = Field(default=None, max_length=50)
    display_order: int = Field(default=0, ge=0)
    is_active: bool = True


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    description: Optional[str] = None
    icon_name: Optional[str] = Field(default=None, max_length=50)
    display_order: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class CategoryOut(CategoryBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    item_count: int = 0
    created_at: datetime


class InventoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    current_stock: int
    reserved_stock: int = 0
    daily_prepared_qty: int
    low_stock_threshold: int
    unit: str
    last_restocked_at: datetime
    is_low_stock: bool = False
    is_out_of_stock: bool = False
    stock_status: str = "IN_STOCK"


class FoodItemCreate(BaseModel):
    category_id: int
    subcategory: Optional[str] = Field(default=None, max_length=100)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    price: Decimal = Field(gt=0, decimal_places=2)
    image_url: Optional[str] = Field(default=None, max_length=500)
    prep_time_minutes: int = Field(default=10, ge=1, le=120)
    is_available: bool = True
    is_veg: Optional[bool] = None
    food_type: FoodType = FoodType.VEG
    is_featured: bool = False
    tags: Optional[str] = Field(default=None, max_length=255)
    initial_stock: int = Field(default=50, ge=0)
    daily_prepared_qty: int = Field(default=50, ge=0)
    low_stock_threshold: int = Field(default=10, ge=0)
    unit: str = Field(default="plates", min_length=1, max_length=30)


class FoodItemUpdate(BaseModel):
    category_id: Optional[int] = None
    subcategory: Optional[str] = Field(default=None, max_length=100)
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    price: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    image_url: Optional[str] = Field(default=None, max_length=500)
    prep_time_minutes: Optional[int] = Field(default=None, ge=1, le=120)
    is_available: Optional[bool] = None
    is_veg: Optional[bool] = None
    food_type: Optional[FoodType] = None
    is_featured: Optional[bool] = None
    tags: Optional[str] = Field(default=None, max_length=255)
    current_stock: Optional[int] = Field(default=None, ge=0)
    daily_prepared_qty: Optional[int] = Field(default=None, ge=0)
    low_stock_threshold: Optional[int] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=30)


class RestockRequest(BaseModel):
    quantity: int = Field(ge=1, le=5000)
    reason: str = Field(default="New Batch", min_length=2, max_length=120)
    update_daily_prepared: bool = True
    notes: Optional[str] = Field(default=None, max_length=300)


class AvailabilityUpdateRequest(BaseModel):
    is_available: bool


class InventorySettingsUpdateRequest(BaseModel):
    current_stock: Optional[int] = Field(default=None, ge=0)
    daily_prepared_qty: Optional[int] = Field(default=None, ge=0)
    low_stock_threshold: Optional[int] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=30)
    reason: Optional[str] = Field(default=None, max_length=120)


class InventoryItemOut(BaseModel):
    food_item_id: int
    name: str
    category_id: int
    category_name: Optional[str] = None
    subcategory: Optional[str] = None
    price: Decimal
    image_url: Optional[str] = None
    food_type: FoodType
    is_available: bool
    current_stock: int
    reserved_stock: int
    daily_prepared_qty: int
    low_stock_threshold: int
    unit: str
    last_restocked_at: datetime
    updated_at: datetime
    is_low_stock: bool
    is_out_of_stock: bool
    stock_status: str


class StockMovementOut(BaseModel):
    id: int
    food_item_id: int
    food_item_name: str
    order_id: Optional[int] = None
    order_number: Optional[str] = None
    performed_by_user_id: Optional[int] = None
    performed_by_name: Optional[str] = None
    performed_by_role: Optional[str] = None
    movement_type: StockMovementType
    previous_qty: int
    change_qty: int
    new_qty: int
    reason: str
    notes: Optional[str] = None
    created_at: datetime


class FoodItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    category_id: int
    category_name: Optional[str] = None
    subcategory: Optional[str] = None
    name: str
    description: Optional[str] = None
    price: Decimal
    image_url: Optional[str] = None
    prep_time_minutes: int
    is_available: bool
    is_veg: bool
    food_type: FoodType
    is_featured: bool
    sample_sales_count: int = 0
    live_sales_count: int = 0
    popularity_score: int = 0
    tags: Optional[str] = None
    inventory: Optional[InventoryOut] = None
    created_at: datetime
    updated_at: datetime
