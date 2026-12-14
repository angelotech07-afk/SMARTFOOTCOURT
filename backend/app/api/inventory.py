from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_admin, require_staff
from app.database.session import get_db
from app.models.enums import StockMovementType
from app.models.menu import FoodCategory, FoodItem, Inventory, StockMovement
from app.models.user import User
from app.schemas.menu import (
    AvailabilityUpdateRequest,
    InventoryItemOut,
    InventorySettingsUpdateRequest,
    RestockRequest,
    StockMovementOut,
)
from app.services.inventory_service import (
    get_inventory_alerts_summary,
    restock_food_item,
    serialize_inventory_item,
    serialize_stock_movement,
    update_inventory_settings,
    update_item_availability,
)
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/inventory", tags=["Inventory & Stock Management"])


@router.get("", response_model=List[InventoryItemOut])
def list_inventory(
    search: Optional[str] = Query(default=None, max_length=100),
    category_id: Optional[int] = Query(default=None, ge=1),
    stock_status: Literal["ALL", "IN_STOCK", "LOW_STOCK", "OUT_OF_STOCK", "ALERTS"] = Query(default="ALL"),
    availability: Literal["all", "available", "unavailable"] = Query(default="all"),
    db: Session = Depends(get_db),
    _staff_or_admin: User = Depends(require_staff),
):
    """List prepared food item inventory for Staff and Admin."""
    q = (
        db.query(FoodItem)
        .join(FoodCategory)
        .options(joinedload(FoodItem.category), joinedload(FoodItem.inventory))
    )

    if category_id is not None:
        q = q.filter(FoodItem.category_id == category_id)
    if availability == "available":
        q = q.filter(FoodItem.is_available.is_(True))
    elif availability == "unavailable":
        q = q.filter(FoodItem.is_available.is_(False))
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                FoodItem.name.ilike(term),
                FoodItem.subcategory.ilike(term),
                FoodCategory.name.ilike(term),
            )
        )

    items = q.order_by(FoodItem.name.asc()).all()
    serialized = [serialize_inventory_item(it) for it in items]

    if stock_status == "LOW_STOCK":
        serialized = [s for s in serialized if s["is_low_stock"]]
    elif stock_status == "OUT_OF_STOCK":
        serialized = [s for s in serialized if s["is_out_of_stock"]]
    elif stock_status == "IN_STOCK":
        serialized = [s for s in serialized if s["stock_status"] == "IN_STOCK"]
    elif stock_status == "ALERTS":
        serialized = [s for s in serialized if s["is_low_stock"] or s["is_out_of_stock"]]

    return serialized


@router.get("/alerts")
def get_inventory_alerts(
    db: Session = Depends(get_db),
    _staff_or_admin: User = Depends(require_staff),
):
    """Return live low-stock and out-of-stock alerts for Staff and Admin dashboards."""
    return get_inventory_alerts_summary(db)


@router.get("/movements", response_model=List[StockMovementOut])
def list_stock_movements(
    food_item_id: Optional[int] = Query(default=None, ge=1),
    movement_type: Optional[StockMovementType] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _staff_or_admin: User = Depends(require_staff),
):
    """Return chronological stock movement audit history for Staff and Admin."""
    q = db.query(StockMovement).options(
        joinedload(StockMovement.food_item),
        joinedload(StockMovement.order),
        joinedload(StockMovement.performed_by),
    )
    if food_item_id is not None:
        q = q.filter(StockMovement.food_item_id == food_item_id)
    if movement_type is not None:
        q = q.filter(StockMovement.movement_type == movement_type)

    rows = q.order_by(StockMovement.created_at.desc(), StockMovement.id.desc()).limit(limit).all()
    return [serialize_stock_movement(m) for m in rows]


@router.post("/{food_item_id}/restock", response_model=InventoryItemOut)
async def restock_item(
    food_item_id: int,
    payload: RestockRequest,
    db: Session = Depends(get_db),
    staff_or_admin: User = Depends(require_staff),
):
    """Add a new prepared batch (+quantity) to existing stock (Staff & Admin)."""
    updated = restock_food_item(
        db,
        food_item_id=food_item_id,
        quantity=payload.quantity,
        reason=payload.reason,
        actor_user=staff_or_admin,
        update_daily_prepared=payload.update_daily_prepared,
        notes=payload.notes,
    )
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return serialize_inventory_item(updated)


@router.patch("/{food_item_id}/availability", response_model=InventoryItemOut)
async def toggle_availability(
    food_item_id: int,
    payload: AvailabilityUpdateRequest,
    db: Session = Depends(get_db),
    _staff_or_admin: User = Depends(require_staff),
):
    """Mark a food item temporarily unavailable or available (Staff & Admin)."""
    updated = update_item_availability(
        db,
        food_item_id=food_item_id,
        is_available=payload.is_available,
    )
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return serialize_inventory_item(updated)


@router.patch("/{food_item_id}/settings", response_model=InventoryItemOut)
async def configure_inventory_settings(
    food_item_id: int,
    payload: InventorySettingsUpdateRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Configure low-stock threshold, unit, daily prepared qty, or stock level (Admin only)."""
    updated = update_inventory_settings(
        db,
        food_item_id=food_item_id,
        actor_user=admin_user,
        current_stock=payload.current_stock,
        daily_prepared_qty=payload.daily_prepared_qty,
        low_stock_threshold=payload.low_stock_threshold,
        unit=payload.unit,
        reason=payload.reason,
    )
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return serialize_inventory_item(updated)
