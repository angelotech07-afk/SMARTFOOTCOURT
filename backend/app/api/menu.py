from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import secrets
from typing import Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import require_admin
from app.database.session import get_db
from app.models.enums import FoodType, OrderStatus, StockMovementType
from app.models.menu import FoodCategory, FoodItem, Inventory
from app.models.order import Order, OrderItem
from app.models.user import User
from app.services.inventory_service import get_inventory_alerts_summary, record_stock_movement
from app.services.ws_manager import ws_manager
from app.schemas.menu import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    FoodItemCreate,
    FoodItemOut,
    FoodItemUpdate,
)

router = APIRouter(prefix="/api/menu", tags=["Menu & Categories"])

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".svg"}

CATEGORY_CROSS_TAG_MAP = {
    "Evening Specials": "evening-special",
    "Snacks & Street Food": "snacks-street-food",
}


def _get_live_sales_map(db: Session) -> Dict[int, int]:
    rows = (
        db.query(OrderItem.food_item_id, func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, OrderItem.order_id == Order.id)
        .filter(
            Order.is_sample_data.is_(False),
            Order.status.notin_([OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED]),
        )
        .group_by(OrderItem.food_item_id)
        .all()
    )
    return {int(fid): int(qty) for fid, qty in rows}


def _serialize_item(item: FoodItem, live_sales_map: Optional[Dict[int, int]] = None) -> FoodItemOut:
    data = FoodItemOut.model_validate(item)
    data.category_name = item.category.name if item.category else None
    live_qty = (live_sales_map or {}).get(item.id, 0)
    data.live_sales_count = live_qty
    data.popularity_score = live_qty + int(item.sample_sales_count or 0)
    return data


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    q = db.query(FoodCategory)
    if not include_inactive:
        q = q.filter(FoodCategory.is_active.is_(True))
    cats = q.order_by(FoodCategory.display_order.asc(), FoodCategory.name.asc()).all()

    items_all = db.query(FoodItem.id, FoodItem.category_id, FoodItem.tags).all()
    result: List[CategoryOut] = []
    for c in cats:
        cross_tag = CATEGORY_CROSS_TAG_MAP.get(c.name)
        count = sum(
            1
            for _fid, cid, tags in items_all
            if cid == c.id or (cross_tag and tags and cross_tag in tags.lower())
        )
        out = CategoryOut.model_validate(c)
        out.item_count = count
        result.append(out)
    return result


@router.get("/subcategories", response_model=List[str])
def list_subcategories(
    category_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(FoodItem.subcategory).filter(FoodItem.subcategory.isnot(None), FoodItem.subcategory != "")
    if category_id is not None:
        cat = db.get(FoodCategory, category_id)
        cross_tag = CATEGORY_CROSS_TAG_MAP.get(cat.name) if cat else None
        if cross_tag:
            q = q.filter(or_(FoodItem.category_id == category_id, FoodItem.tags.ilike(f"%{cross_tag}%")))
        else:
            q = q.filter(FoodItem.category_id == category_id)
    rows = q.distinct().order_by(FoodItem.subcategory.asc()).all()
    return [r[0] for r in rows if r[0]]


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    if db.query(FoodCategory).filter(FoodCategory.name.ilike(name)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists.")
    cat = FoodCategory(
        name=name,
        description=payload.description,
        icon_name=payload.icon_name,
        display_order=payload.display_order,
        is_active=payload.is_active,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    out = CategoryOut.model_validate(cat)
    out.item_count = 0
    return out


@router.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.get(FoodCategory, category_id)
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    if payload.name is not None:
        cat.name = payload.name.strip()
    if payload.description is not None:
        cat.description = payload.description
    if payload.icon_name is not None:
        cat.icon_name = payload.icon_name
    if payload.display_order is not None:
        cat.display_order = payload.display_order
    if payload.is_active is not None:
        cat.is_active = payload.is_active
    db.commit()
    db.refresh(cat)
    out = CategoryOut.model_validate(cat)
    out.item_count = len(cat.items)
    return out


@router.delete("/categories/{category_id}", status_code=status.HTTP_200_OK)
def delete_category(
    category_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.get(FoodCategory, category_id)
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    if cat.items:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete category that still contains food items. Reassign or remove items first.",
        )
    db.delete(cat)
    db.commit()
    return {"message": "Category deleted successfully."}


@router.get("/items", response_model=List[FoodItemOut])
def list_food_items(
    search: Optional[str] = Query(default=None, max_length=100),
    category_id: Optional[int] = Query(default=None, ge=1),
    subcategory: Optional[str] = Query(default=None, max_length=100),
    food_type: Optional[FoodType] = Query(default=None),
    veg_only: Optional[bool] = Query(default=None),
    price_range: Optional[Literal["under_30", "30_to_60", "60_to_100", "above_100"]] = Query(default=None),
    min_price: Optional[Decimal] = Query(default=None, ge=0),
    max_price: Optional[Decimal] = Query(default=None, ge=0),
    availability: Optional[Literal["all", "available", "unavailable"]] = Query(default=None),
    available_only: bool = Query(default=False),
    max_prep_time: Optional[int] = Query(default=None, ge=1, le=120),
    featured_only: Optional[bool] = Query(default=None),
    sort_by: Literal[
        "popular",
        "price_asc",
        "price_desc",
        "newest",
        "prep_time_asc",
        "alphabetical",
    ] = Query(default="popular"),
    db: Session = Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="min_price cannot exceed max_price.")

    q = (
        db.query(FoodItem)
        .join(FoodCategory)
        .options(joinedload(FoodItem.category), joinedload(FoodItem.inventory))
    )

    if category_id is not None:
        cat = db.get(FoodCategory, category_id)
        cross_tag = CATEGORY_CROSS_TAG_MAP.get(cat.name) if cat else None
        if cross_tag:
            q = q.filter(or_(FoodItem.category_id == category_id, FoodItem.tags.ilike(f"%{cross_tag}%")))
        else:
            q = q.filter(FoodItem.category_id == category_id)

    if subcategory:
        q = q.filter(FoodItem.subcategory.ilike(subcategory.strip()))

    if food_type is not None:
        q = q.filter(FoodItem.food_type == food_type)
    elif veg_only is True:
        q = q.filter(FoodItem.food_type == FoodType.VEG)

    if price_range == "under_30":
        q = q.filter(FoodItem.price < Decimal("30.00"))
    elif price_range == "30_to_60":
        q = q.filter(FoodItem.price >= Decimal("30.00"), FoodItem.price <= Decimal("60.00"))
    elif price_range == "60_to_100":
        q = q.filter(FoodItem.price >= Decimal("60.00"), FoodItem.price <= Decimal("100.00"))
    elif price_range == "above_100":
        q = q.filter(FoodItem.price > Decimal("100.00"))

    if min_price is not None:
        q = q.filter(FoodItem.price >= min_price)
    if max_price is not None:
        q = q.filter(FoodItem.price <= max_price)

    if availability == "available" or available_only:
        q = q.filter(
            FoodItem.is_available.is_(True),
            FoodCategory.is_active.is_(True),
            FoodItem.inventory.has(Inventory.current_stock > 0),
        )
    elif availability == "unavailable":
        q = q.filter(
            or_(
                FoodItem.is_available.is_(False),
                ~FoodItem.inventory.has(Inventory.current_stock > 0),
            )
        )

    if max_prep_time is not None:
        q = q.filter(FoodItem.prep_time_minutes <= max_prep_time)

    if featured_only is True:
        q = q.filter(FoodItem.is_featured.is_(True))

    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                FoodItem.name.ilike(term),
                FoodItem.description.ilike(term),
                FoodItem.subcategory.ilike(term),
                FoodItem.tags.ilike(term),
                FoodCategory.name.ilike(term),
            )
        )

    items = q.all()
    live_sales = _get_live_sales_map(db)
    serialized = [_serialize_item(item, live_sales) for item in items]

    if sort_by == "price_asc":
        serialized.sort(key=lambda x: (x.price, x.name.lower()))
    elif sort_by == "price_desc":
        serialized.sort(key=lambda x: (-x.price, x.name.lower()))
    elif sort_by == "newest":
        serialized.sort(key=lambda x: (x.created_at, x.id), reverse=True)
    elif sort_by == "prep_time_asc":
        serialized.sort(key=lambda x: (x.prep_time_minutes, x.name.lower()))
    elif sort_by == "alphabetical":
        serialized.sort(key=lambda x: x.name.lower())
    else:  # "popular"
        serialized.sort(key=lambda x: (-x.popularity_score, -int(x.is_featured), x.name.lower()))

    return serialized


@router.get("/items/{item_id}", response_model=FoodItemOut)
def get_food_item(item_id: int, db: Session = Depends(get_db)):
    item = db.get(FoodItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")
    live_sales = _get_live_sales_map(db)
    return _serialize_item(item, live_sales)


@router.post("/items", response_model=FoodItemOut, status_code=status.HTTP_201_CREATED)
async def create_food_item(
    payload: FoodItemCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.get(FoodCategory, payload.category_id)
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    name = payload.name.strip()
    if db.query(FoodItem).filter(FoodItem.name.ilike(name)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A food item with this name already exists.")

    resolved_food_type = payload.food_type
    if payload.is_veg is False and payload.food_type == FoodType.VEG:
        resolved_food_type = FoodType.NON_VEG
    resolved_is_veg = resolved_food_type == FoodType.VEG

    item = FoodItem(
        category_id=payload.category_id,
        subcategory=payload.subcategory.strip() if payload.subcategory else None,
        name=name,
        description=payload.description,
        price=payload.price,
        image_url=payload.image_url,
        prep_time_minutes=payload.prep_time_minutes,
        is_available=payload.is_available,
        is_veg=resolved_is_veg,
        food_type=resolved_food_type,
        is_featured=payload.is_featured,
        tags=payload.tags,
    )
    db.add(item)
    db.flush()

    inv = Inventory(
        food_item_id=item.id,
        current_stock=payload.initial_stock,
        reserved_stock=0,
        daily_prepared_qty=payload.daily_prepared_qty,
        low_stock_threshold=payload.low_stock_threshold,
        unit=payload.unit.strip(),
        last_restocked_at=datetime.now(timezone.utc),
    )
    db.add(inv)
    db.flush()
    record_stock_movement(
        db,
        food_item_id=item.id,
        inventory_id=inv.id,
        movement_type=StockMovementType.INITIAL_STOCK,
        previous_qty=0,
        change_qty=payload.initial_stock,
        new_qty=payload.initial_stock,
        reason="Initial stock created",
        performed_by_user_id=_admin.id,
    )
    db.commit()
    db.refresh(item)
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    return _serialize_item(item)


@router.put("/items/{item_id}", response_model=FoodItemOut)
async def update_food_item(
    item_id: int,
    payload: FoodItemUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    item = db.get(FoodItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")

    if payload.category_id is not None:
        if not db.get(FoodCategory, payload.category_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target category not found.")
        item.category_id = payload.category_id
    if payload.subcategory is not None:
        item.subcategory = payload.subcategory.strip() or None
    if payload.name is not None:
        new_name = payload.name.strip()
        dup = db.query(FoodItem).filter(FoodItem.name.ilike(new_name), FoodItem.id != item.id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Another food item with this name already exists.")
        item.name = new_name
    if payload.description is not None:
        item.description = payload.description
    if payload.price is not None:
        item.price = payload.price
    if payload.image_url is not None:
        item.image_url = payload.image_url
    if payload.prep_time_minutes is not None:
        item.prep_time_minutes = payload.prep_time_minutes
    if payload.is_available is not None:
        item.is_available = payload.is_available
    if payload.food_type is not None:
        item.food_type = payload.food_type
        item.is_veg = payload.food_type == FoodType.VEG
    elif payload.is_veg is not None:
        item.is_veg = payload.is_veg
        item.food_type = FoodType.VEG if payload.is_veg else FoodType.NON_VEG
    if payload.is_featured is not None:
        item.is_featured = payload.is_featured
    if payload.tags is not None:
        item.tags = payload.tags

    needs_inv = any(
        val is not None
        for val in (payload.current_stock, payload.daily_prepared_qty, payload.low_stock_threshold, payload.unit)
    )
    if item.inventory is None and needs_inv:
        item.inventory = Inventory(food_item_id=item.id, current_stock=0, reserved_stock=0)
        db.add(item.inventory)
        db.flush()

    if item.inventory:
        if payload.current_stock is not None:
            prev_qty = int(item.inventory.current_stock)
            new_qty = int(payload.current_stock)
            if new_qty != prev_qty:
                item.inventory.current_stock = new_qty
                item.inventory.last_restocked_at = datetime.now(timezone.utc)
                record_stock_movement(
                    db,
                    food_item_id=item.id,
                    inventory_id=item.inventory.id,
                    movement_type=StockMovementType.MANUAL_ADJUSTMENT,
                    previous_qty=prev_qty,
                    change_qty=new_qty - prev_qty,
                    new_qty=new_qty,
                    reason="Admin menu stock edit",
                    performed_by_user_id=_admin.id,
                )
        if payload.daily_prepared_qty is not None:
            item.inventory.daily_prepared_qty = payload.daily_prepared_qty
        if payload.low_stock_threshold is not None:
            item.inventory.low_stock_threshold = payload.low_stock_threshold
        if payload.unit is not None and payload.unit.strip():
            item.inventory.unit = payload.unit.strip()[:30]

    db.commit()
    db.refresh(item)
    await ws_manager.broadcast_inventory_event("inventory_updated", get_inventory_alerts_summary(db))
    live_sales = _get_live_sales_map(db)
    return _serialize_item(item, live_sales)


@router.delete("/items/{item_id}", status_code=status.HTTP_200_OK)
def delete_food_item(
    item_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    item = db.get(FoodItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food item not found.")

    has_orders = db.query(OrderItem).filter(OrderItem.food_item_id == item_id).first() is not None
    if has_orders:
        item.is_available = False
        db.commit()
        return {
            "deleted": False,
            "archived": True,
            "message": "Item has existing order history so it was marked unavailable instead of hard-deleted to preserve referential integrity.",
        }

    db.delete(item)
    db.commit()
    return {"deleted": True, "archived": False, "message": "Food item deleted permanently."}


@router.post("/upload-image")
async def upload_food_image(
    file: UploadFile = File(...),
    _admin: User = Depends(require_admin),
):
    settings = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image exceeds maximum size of {settings.MAX_UPLOAD_MB} MB.",
        )

    upload_dir = settings.resolved_upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"food_{secrets.token_hex(8)}{ext}"
    dest = upload_dir / safe_name
    dest.write_bytes(content)

    return {"image_url": f"/static/uploads/{safe_name}", "filename": safe_name}
