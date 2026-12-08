from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_admin, require_staff
from app.database.session import get_db
from app.ml.engine import (
    get_food_trend_analysis,
    get_wastage_reduction_insights,
    train_and_evaluate_models,
)
from app.models.enums import COLLECTABLE_ORDER_STATUSES, COLLECTED_ORDER_STATUSES, OrderStatus, PaymentStatus
from app.models.menu import FoodCategory, FoodItem
from app.models.order import Order, OrderItem
from app.models.user import User

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Machine Learning"])


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


@router.get("/dashboard")
def get_analytics_dashboard(
    include_sample: bool = Query(default=True),
    db: Session = Depends(get_db),
    _staff_or_admin: User = Depends(require_staff),
):
    q = db.query(Order)
    if not include_sample:
        q = q.filter(Order.is_sample_data.is_(False))
    orders = q.all()

    paid_orders = [
        o for o in orders
        if o.status not in (OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED)
        and any(p.status == PaymentStatus.SUCCESSFUL for p in o.payments)
    ]

    # Daily revenue & order count (last 14 days)
    now = datetime.now(timezone.utc)
    daily_map = defaultdict(lambda: {"revenue": 0.0, "orders": 0, "completed": 0, "cancelled": 0})
    for i in range(13, -1, -1):
        d = (now.date() - timedelta(days=i)).isoformat()
        daily_map[d]

    weekly_map = defaultdict(lambda: {"revenue": 0.0, "orders": 0})
    monthly_map = defaultdict(lambda: {"revenue": 0.0, "orders": 0})
    hourly_map = {h: 0 for h in range(8, 21)}

    for o in orders:
        dt = _utc(o.created_at)
        d_key = dt.date().isoformat()
        if d_key in daily_map:
            if o.status in COLLECTED_ORDER_STATUSES:
                daily_map[d_key]["completed"] += 1
            elif o.status == OrderStatus.CANCELLED:
                daily_map[d_key]["cancelled"] += 1

    for o in paid_orders:
        dt = _utc(o.created_at)
        d_key = dt.date().isoformat()
        amt = float(o.total_amount)
        if d_key in daily_map:
            daily_map[d_key]["revenue"] += amt
            daily_map[d_key]["orders"] += 1

        iso_year, iso_week, _ = dt.isocalendar()
        w_key = f"{iso_year}-W{iso_week:02d}"
        weekly_map[w_key]["revenue"] += amt
        weekly_map[w_key]["orders"] += 1

        m_key = dt.strftime("%Y-%m")
        monthly_map[m_key]["revenue"] += amt
        monthly_map[m_key]["orders"] += 1

        if dt.hour in hourly_map:
            hourly_map[dt.hour] += 1

    # Popular food items & Category distribution
    paid_ids = {o.id for o in paid_orders}
    item_totals = defaultdict(lambda: {"name": "", "quantity": 0, "revenue": 0.0})
    category_totals = defaultdict(lambda: {"category": "", "quantity": 0, "revenue": 0.0})

    if paid_ids:
        order_items = (
            db.query(OrderItem, FoodItem, FoodCategory)
            .join(FoodItem, OrderItem.food_item_id == FoodItem.id)
            .join(FoodCategory, FoodItem.category_id == FoodCategory.id)
            .filter(OrderItem.order_id.in_(paid_ids))
            .all()
        )
        for oi, fi, cat in order_items:
            item_totals[fi.id]["name"] = fi.name
            item_totals[fi.id]["quantity"] += int(oi.quantity)
            item_totals[fi.id]["revenue"] += float(oi.line_total)

            category_totals[cat.id]["category"] = cat.name
            category_totals[cat.id]["quantity"] += int(oi.quantity)
            category_totals[cat.id]["revenue"] += float(oi.line_total)

    popular_items = sorted(item_totals.values(), key=lambda x: x["quantity"], reverse=True)[:10]
    for p in popular_items:
        p["revenue"] = round(p["revenue"], 2)

    cat_dist = sorted(category_totals.values(), key=lambda x: x["revenue"], reverse=True)
    for c in cat_dist:
        c["revenue"] = round(c["revenue"], 2)

    completed_count = sum(1 for o in orders if o.status in COLLECTED_ORDER_STATUSES)
    cancelled_count = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)
    in_progress_count = sum(
        1 for o in orders if o.status in COLLECTABLE_ORDER_STATUSES
    )

    return {
        "includes_sample_data": include_sample and any(o.is_sample_data for o in orders),
        "daily_revenue": [
            {
                "date": k,
                "revenue": round(v["revenue"], 2),
                "orders": v["orders"],
                "completed": v["completed"],
                "cancelled": v["cancelled"],
            }
            for k, v in sorted(daily_map.items())
        ],
        "weekly_revenue": [
            {"week": k, "revenue": round(v["revenue"], 2), "orders": v["orders"]}
            for k, v in sorted(weekly_map.items())[-8:]
        ],
        "monthly_revenue": [
            {"month": k, "revenue": round(v["revenue"], 2), "orders": v["orders"]}
            for k, v in sorted(monthly_map.items())[-12:]
        ],
        "popular_items": popular_items,
        "category_distribution": cat_dist,
        "peak_hours": [
            {"hour": f"{h:02d}:00", "orders": count}
            for h, count in sorted(hourly_map.items())
        ],
        "order_outcomes": [
            {"name": "Completed", "value": completed_count},
            {"name": "Cancelled", "value": cancelled_count},
            {"name": "Active Queue", "value": in_progress_count},
        ],
    }


@router.post("/ml/train")
def trigger_ml_training(
    target_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return train_and_evaluate_models(db, target_date=target_date)


@router.get("/ml/insights")
def get_ml_insights(
    retrain: bool = Query(default=False),
    db: Session = Depends(get_db),
    _staff_or_admin: User = Depends(require_staff),
):
    settings = get_settings()
    summary_file = settings.resolved_ml_models_dir / "ml_summary.json"
    if retrain or not summary_file.exists():
        ml_summary = train_and_evaluate_models(db)
    else:
        ml_summary = json.loads(summary_file.read_text(encoding="utf-8"))

    trends = get_food_trend_analysis(db)
    wastage = get_wastage_reduction_insights(db, ml_summary=ml_summary)

    return {
        "forecast": ml_summary,
        "trends": trends,
        "wastage": wastage,
    }
