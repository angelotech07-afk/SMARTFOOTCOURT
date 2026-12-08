from collections import Counter
from datetime import date, datetime, timedelta, timezone
from itertools import combinations
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.analytics import DemandPrediction, FoodWastageRecord
from app.models.enums import OrderStatus
from app.models.menu import FoodItem
from app.models.order import Order, OrderItem

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _slot_for_hour(hour: int) -> str:
    if 7 <= hour < 12:
        return "Morning"
    if 12 <= hour < 16:
        return "Afternoon"
    return "Evening"


def _load_order_history_df(db: Session) -> pd.DataFrame:
    rows = (
        db.query(
            Order.id.label("order_id"),
            Order.created_at.label("created_at"),
            Order.status.label("status"),
            Order.total_amount.label("total_amount"),
            Order.is_sample_data.label("is_sample_data"),
            OrderItem.food_item_id.label("food_item_id"),
            OrderItem.item_name_snapshot.label("item_name"),
            OrderItem.quantity.label("quantity"),
            OrderItem.line_total.label("line_total"),
            FoodItem.price.label("price"),
            FoodItem.category_id.label("category_id"),
        )
        .join(OrderItem, Order.id == OrderItem.order_id)
        .join(FoodItem, OrderItem.food_item_id == FoodItem.id)
        .filter(Order.status != OrderStatus.AWAITING_PAYMENT, Order.status != OrderStatus.CANCELLED)
        .all()
    )
    if not rows:
        return pd.DataFrame()

    data = []
    for r in rows:
        dt = r.created_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        data.append(
            {
                "order_id": r.order_id,
                "created_at": dt,
                "order_date": dt.date(),
                "day_of_week": dt.weekday(),
                "day_name": DAY_NAMES[dt.weekday()],
                "hour": dt.hour,
                "time_slot": _slot_for_hour(dt.hour),
                "is_sample_data": bool(r.is_sample_data),
                "food_item_id": r.food_item_id,
                "item_name": r.item_name,
                "quantity": int(r.quantity),
                "line_total": float(r.line_total),
                "price": float(r.price),
                "category_id": int(r.category_id),
            }
        )
    return pd.DataFrame(data)


def train_and_evaluate_models(db: Session, target_date: date | None = None) -> Dict[str, Any]:
    """Train Model 1 (Food Demand) and Model 2 (Peak Hour), save artifacts, and persist predictions."""
    settings = get_settings()
    models_dir = settings.resolved_ml_models_dir
    models_dir.mkdir(parents=True, exist_ok=True)

    df = _load_order_history_df(db)
    food_items = db.query(FoodItem).all()
    if target_date is None:
        target_date = datetime.now(timezone.utc).date() + timedelta(days=1)

    if df.empty or len(df) < 15:
        return {
            "status": "insufficient_data",
            "message": (
                "Insufficient historical order data (< 15 line items) to train regression models reliably. "
                "Run database/seed.py or place more orders first."
            ),
            "total_records": len(df),
            "based_on_sample_data": bool(df["is_sample_data"].any()) if not df.empty else False,
            "demand_predictions": [],
            "peak_hours": {},
        }

    based_on_sample = bool(df["is_sample_data"].any())
    sample_ratio = float(df["is_sample_data"].mean())

    # ---------------------------------------------------------
    # MODEL 1: Food Demand Prediction (Daily Item-Level Regression)
    # ---------------------------------------------------------
    daily_item = (
        df.groupby(["food_item_id", "item_name", "category_id", "price", "order_date", "day_of_week"])["quantity"]
        .sum()
        .reset_index()
        .sort_values(["food_item_id", "order_date"])
    )

    daily_item["is_weekend"] = daily_item["day_of_week"].isin([5, 6]).astype(int)
    daily_item["lag_1_qty"] = daily_item.groupby("food_item_id")["quantity"].shift(1).fillna(daily_item["quantity"])
    daily_item["rolling_3d_avg"] = (
        daily_item.groupby("food_item_id")["quantity"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
        .fillna(daily_item["quantity"])
    )
    daily_item["rolling_7d_avg"] = (
        daily_item.groupby("food_item_id")["quantity"]
        .transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
        .fillna(daily_item["quantity"])
    )
    daily_item["day_sin"] = np.sin(2 * np.pi * daily_item["day_of_week"] / 7.0)
    daily_item["day_cos"] = np.cos(2 * np.pi * daily_item["day_of_week"] / 7.0)

    feature_cols_m1 = [
        "food_item_id",
        "category_id",
        "price",
        "day_of_week",
        "is_weekend",
        "lag_1_qty",
        "rolling_3d_avg",
        "rolling_7d_avg",
        "day_sin",
        "day_cos",
    ]
    X1 = daily_item[feature_cols_m1]
    y1 = daily_item["quantity"].astype(float)

    if len(daily_item) >= 20:
        X1_train, X1_test, y1_train, y1_test = train_test_split(X1, y1, test_size=0.2, random_state=42)
    else:
        X1_train, X1_test, y1_train, y1_test = X1, X1, y1, y1

    demand_model = RandomForestRegressor(n_estimators=150, max_depth=8, random_state=42)
    demand_model.fit(X1_train, y1_train)
    y1_pred_test = np.maximum(0.0, demand_model.predict(X1_test))

    mae_m1 = float(mean_absolute_error(y1_test, y1_pred_test))
    rmse_m1 = float(root_mean_squared_error(y1_test, y1_pred_test))

    joblib.dump(demand_model, models_dir / "demand_model.joblib")

    # Save Matplotlib Predicted vs Actual Demand chart
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(y1_test, y1_pred_test, alpha=0.7, color="#0f766e", edgecolors="#ffffff", s=60, label="Test samples")
    max_val = max(float(y1_test.max()), float(y1_pred_test.max()), 1.0)
    ax.plot([0, max_val], [0, max_val], "--", color="#f97316", linewidth=1.8, label="Ideal y = x")
    ax.set_title(f"Food Demand Prediction: Actual vs Predicted (MAE={mae_m1:.2f}, RMSE={rmse_m1:.2f})")
    ax.set_xlabel("Actual Daily Quantity Sold")
    ax.set_ylabel("Predicted Daily Quantity")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(models_dir / "demand_actual_vs_predicted.png", dpi=130)
    plt.close(fig)

    # Predict next target_date demand for every menu item
    target_dow = target_date.weekday()
    target_is_weekend = 1 if target_dow in (5, 6) else 0
    target_sin = float(np.sin(2 * np.pi * target_dow / 7.0))
    target_cos = float(np.cos(2 * np.pi * target_dow / 7.0))

    # Replace existing predictions for target_date
    db.query(DemandPrediction).filter(DemandPrediction.target_date == target_date).delete()

    item_predictions: List[Dict[str, Any]] = []
    for fi in food_items:
        item_hist = daily_item[daily_item["food_item_id"] == fi.id]
        if item_hist.empty:
            hist_avg = 0.0
            lag1 = 0.0
            r3 = 0.0
            r7 = 0.0
            pred_val = 0.0
        else:
            hist_avg = float(item_hist["quantity"].mean())
            lag1 = float(item_hist["quantity"].iloc[-1])
            r3 = float(item_hist["quantity"].tail(3).mean())
            r7 = float(item_hist["quantity"].tail(7).mean())
            row_df = pd.DataFrame(
                [
                    {
                        "food_item_id": fi.id,
                        "category_id": fi.category_id,
                        "price": float(fi.price),
                        "day_of_week": target_dow,
                        "is_weekend": target_is_weekend,
                        "lag_1_qty": lag1,
                        "rolling_3d_avg": r3,
                        "rolling_7d_avg": r7,
                        "day_sin": target_sin,
                        "day_cos": target_cos,
                    }
                ]
            )
            pred_val = max(0.0, float(demand_model.predict(row_df)[0]))

        # Buffer of 8% rounded up for safety stock without excessive over-prep
        rec_qty = int(np.ceil(pred_val * 1.08)) if pred_val > 0 else 0

        pred_row = DemandPrediction(
            food_item_id=fi.id,
            target_date=target_date,
            day_of_week=DAY_NAMES[target_dow],
            actual_historical_avg=round(hist_avg, 2),
            predicted_demand=round(pred_val, 2),
            recommended_prep_qty=rec_qty,
            model_name="RandomForestRegressor",
            mae_score=round(mae_m1, 3),
            rmse_score=round(rmse_m1, 3),
            is_based_on_sample_data=based_on_sample,
        )
        db.add(pred_row)

        prepared_today = fi.inventory.daily_prepared_qty if fi.inventory else rec_qty
        item_predictions.append(
            {
                "food_item_id": fi.id,
                "food_item_name": fi.name,
                "category_name": fi.category.name if fi.category else "General",
                "target_date": target_date.isoformat(),
                "day_of_week": DAY_NAMES[target_dow],
                "actual_historical_avg": round(hist_avg, 2),
                "predicted_demand": round(pred_val, 2),
                "recommended_prep_qty": rec_qty,
                "current_daily_prepared_qty": prepared_today,
                "is_available": fi.is_available,
            }
        )

    # ---------------------------------------------------------
    # MODEL 2: Peak Hour Prediction
    # ---------------------------------------------------------
    hourly = (
        df.groupby(["order_date", "day_of_week", "hour"])["order_id"]
        .nunique()
        .reset_index(name="order_count")
    )
    hourly["is_weekend"] = hourly["day_of_week"].isin([5, 6]).astype(int)
    hourly["hour_sin"] = np.sin(2 * np.pi * hourly["hour"] / 24.0)
    hourly["hour_cos"] = np.cos(2 * np.pi * hourly["hour"] / 24.0)

    X2 = hourly[["hour", "day_of_week", "is_weekend", "hour_sin", "hour_cos"]]
    y2 = hourly["order_count"].astype(float)

    if len(hourly) >= 20:
        X2_train, X2_test, y2_train, y2_test = train_test_split(X2, y2, test_size=0.2, random_state=42)
    else:
        X2_train, X2_test, y2_train, y2_test = X2, X2, y2, y2

    peak_model = GradientBoostingRegressor(n_estimators=120, max_depth=4, random_state=42)
    peak_model.fit(X2_train, y2_train)
    y2_pred = np.maximum(0.0, peak_model.predict(X2_test))
    mae_m2 = float(mean_absolute_error(y2_test, y2_pred))
    rmse_m2 = float(root_mean_squared_error(y2_test, y2_pred))

    joblib.dump(peak_model, models_dir / "peak_hour_model.joblib")

    canteen_hours = list(range(8, 21))
    hour_preds = []
    for h in canteen_hours:
        h_df = pd.DataFrame(
            [
                {
                    "hour": h,
                    "day_of_week": target_dow,
                    "is_weekend": target_is_weekend,
                    "hour_sin": float(np.sin(2 * np.pi * h / 24.0)),
                    "hour_cos": float(np.cos(2 * np.pi * h / 24.0)),
                }
            ]
        )
        pred_orders = max(0.0, float(peak_model.predict(h_df)[0]))
        hist_avg_orders = float(hourly[hourly["hour"] == h]["order_count"].mean()) if not hourly[hourly["hour"] == h].empty else 0.0
        hour_preds.append(
            {
                "hour": h,
                "label": f"{h:02d}:00",
                "slot": _slot_for_hour(h),
                "historical_avg_orders": round(hist_avg_orders, 2),
                "predicted_orders": round(pred_orders, 2),
            }
        )

    slot_totals = {"Morning": 0.0, "Afternoon": 0.0, "Evening": 0.0}
    for hp in hour_preds:
        slot_totals[hp["slot"]] += hp["predicted_orders"]

    sorted_hours = sorted(hour_preds, key=lambda x: x["predicted_orders"], reverse=True)
    expected_peak_hours = [h["label"] for h in sorted_hours[:3]]

    dow_totals = df.groupby("day_name")["order_id"].nunique().to_dict()
    busiest_day = max(dow_totals, key=dow_totals.get) if dow_totals else DAY_NAMES[target_dow]

    # Save Matplotlib Peak Hours plot
    fig2, ax2 = plt.subplots(figsize=(8, 4.2))
    labels = [h["label"] for h in hour_preds]
    vals = [h["predicted_orders"] for h in hour_preds]
    ax2.bar(labels, vals, color="#ea580c", alpha=0.88)
    ax2.set_title(f"Predicted Hourly Order Demand ({DAY_NAMES[target_dow]})")
    ax2.set_xlabel("Hour of Day")
    ax2.set_ylabel("Predicted Orders")
    ax2.tick_params(axis="x", rotation=45)
    ax2.grid(axis="y", alpha=0.25)
    fig2.tight_layout()
    fig2.savefig(models_dir / "peak_hours_forecast.png", dpi=130)
    plt.close(fig2)

    db.commit()

    summary = {
        "status": "trained",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "target_date": target_date.isoformat(),
        "total_line_items_used": len(df),
        "unique_orders_used": int(df["order_id"].nunique()),
        "based_on_sample_data": based_on_sample,
        "sample_data_ratio": round(sample_ratio, 3),
        "data_provenance_note": (
            f"Model trained on {len(df)} order line items ({round(sample_ratio * 100, 1)}% labelled academic sample data)."
            if based_on_sample
            else f"Model trained exclusively on {len(df)} live production order line items."
        ),
        "demand_model": {
            "algorithm": "RandomForestRegressor (n_estimators=150, max_depth=8)",
            "features": feature_cols_m1,
            "mae": round(mae_m1, 3),
            "rmse": round(rmse_m1, 3),
        },
        "peak_hour_model": {
            "algorithm": "GradientBoostingRegressor (n_estimators=120, max_depth=4)",
            "mae": round(mae_m2, 3),
            "rmse": round(rmse_m2, 3),
            "morning_demand": round(slot_totals["Morning"], 2),
            "afternoon_demand": round(slot_totals["Afternoon"], 2),
            "evening_demand": round(slot_totals["Evening"], 2),
            "expected_peak_hours": expected_peak_hours,
            "busiest_day_of_week": busiest_day,
            "hourly_forecast": hour_preds,
            "day_of_week_distribution": [{"day": d, "orders": int(dow_totals.get(d, 0))} for d in DAY_NAMES],
        },
        "demand_predictions": sorted(item_predictions, key=lambda x: x["predicted_demand"], reverse=True),
        "charts": {
            "demand_chart_url": "/ml-artifacts/demand_actual_vs_predicted.png",
            "peak_hours_chart_url": "/ml-artifacts/peak_hours_forecast.png",
        },
    }

    (models_dir / "ml_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def get_food_trend_analysis(db: Session) -> Dict[str, Any]:
    """Model 3: Popular/least popular items, frequently bought combos, and daily/weekly sales trends."""
    df = _load_order_history_df(db)
    if df.empty:
        return {
            "most_popular_items": [],
            "least_popular_items": [],
            "frequent_combinations": [],
            "daily_trends": [],
            "weekly_trends": [],
            "based_on_sample_data": False,
        }

    item_agg = (
        df.groupby(["food_item_id", "item_name"])
        .agg(total_qty=("quantity", "sum"), total_revenue=("line_total", "sum"), order_count=("order_id", "nunique"))
        .reset_index()
        .sort_values("total_qty", ascending=False)
    )
    records = item_agg.to_dict(orient="records")
    for r in records:
        r["total_revenue"] = round(float(r["total_revenue"]), 2)
        r["total_qty"] = int(r["total_qty"])
        r["order_count"] = int(r["order_count"])

    most_popular = records[:5]
    least_popular = list(reversed(records[-5:])) if len(records) >= 5 else list(reversed(records))

    # Co-occurrence mining for frequently ordered item pairs
    order_baskets = df.groupby("order_id")["item_name"].apply(lambda s: sorted(set(s))).tolist()
    pair_counter: Counter = Counter()
    for basket in order_baskets:
        if len(basket) >= 2:
            for a, b in combinations(basket, 2):
                pair_counter[(a, b)] += 1

    total_multi_orders = max(1, sum(1 for b in order_baskets if len(b) >= 2))
    combos = [
        {
            "item_a": pair[0],
            "item_b": pair[1],
            "co_occurrence_count": count,
            "pair_share_pct": round((count / total_multi_orders) * 100, 1),
        }
        for pair, count in pair_counter.most_common(6)
    ]

    daily = (
        df.groupby("order_date")
        .agg(orders=("order_id", "nunique"), items_sold=("quantity", "sum"), revenue=("line_total", "sum"))
        .reset_index()
        .sort_values("order_date")
        .tail(14)
    )
    daily_trends = [
        {
            "date": row["order_date"].isoformat(),
            "orders": int(row["orders"]),
            "items_sold": int(row["items_sold"]),
            "revenue": round(float(row["revenue"]), 2),
        }
        for _, row in daily.iterrows()
    ]

    df["week"] = pd.to_datetime(df["order_date"]).dt.to_period("W").astype(str)
    weekly = (
        df.groupby("week")
        .agg(orders=("order_id", "nunique"), items_sold=("quantity", "sum"), revenue=("line_total", "sum"))
        .reset_index()
        .tail(8)
    )
    weekly_trends = [
        {
            "week": row["week"],
            "orders": int(row["orders"]),
            "items_sold": int(row["items_sold"]),
            "revenue": round(float(row["revenue"]), 2),
        }
        for _, row in weekly.iterrows()
    ]

    return {
        "most_popular_items": most_popular,
        "least_popular_items": least_popular,
        "frequent_combinations": combos,
        "daily_trends": daily_trends,
        "weekly_trends": weekly_trends,
        "based_on_sample_data": bool(df["is_sample_data"].any()),
    }


def get_wastage_reduction_insights(db: Session, ml_summary: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Model 4: Compare predicted demand vs prepared/ordered quantities and recorded wastage logs."""
    if ml_summary is None:
        settings = get_settings()
        summary_path = settings.resolved_ml_models_dir / "ml_summary.json"
        if summary_path.exists():
            ml_summary = json.loads(summary_path.read_text(encoding="utf-8"))
        else:
            ml_summary = train_and_evaluate_models(db)

    wastage_rows = db.query(FoodWastageRecord).order_by(FoodWastageRecord.record_date.desc()).all()
    measured_records = [w for w in wastage_rows if w.is_measured and w.recorded_wastage_qty is not None]
    sample_wastage_records = [w for w in wastage_rows if w.is_sample_data]

    recommendations = []
    for pred in ml_summary.get("demand_predictions", []):
        prepared = int(pred.get("current_daily_prepared_qty", 0))
        recommended = int(pred.get("recommended_prep_qty", 0))
        predicted = float(pred.get("predicted_demand", 0.0))
        diff = prepared - recommended

        if diff >= 8:
            risk = "High Over-Prep Risk"
            action = f"Reduce daily prep from {prepared} to {recommended} units (potential surplus of {diff} plates)."
        elif diff >= 3:
            risk = "Moderate Surplus Risk"
            action = f"Trim batch slightly from {prepared} to {recommended} units to minimize end-of-day surplus."
        elif diff <= -5:
            risk = "Under-Prep / Stockout Risk"
            action = f"Increase daily prep from {prepared} to {recommended} units to meet predicted demand ({predicted:.1f})."
        else:
            risk = "Optimal Balance"
            action = f"Current prep ({prepared}) aligns closely with ML recommendation ({recommended})."

        recommendations.append(
            {
                "food_item_id": pred["food_item_id"],
                "food_item_name": pred["food_item_name"],
                "current_daily_prepared_qty": prepared,
                "predicted_demand": predicted,
                "recommended_prep_qty": recommended,
                "estimated_gap": diff,
                "risk_level": risk,
                "recommendation": action,
            }
        )

    return {
        "has_measured_physical_wastage": len(measured_records) > 0,
        "measured_wastage_records_count": len(measured_records),
        "sample_wastage_records_count": len(sample_wastage_records),
        "measurement_disclaimer": (
            f"Physical wastage logs exist for {len(measured_records)} entry/entries; remaining surplus values are "
            "demand-vs-preparation estimates rather than physically weighed food waste."
            if len(measured_records) > 0
            else "No physically weighed wastage entries have been logged by staff/admin yet. "
            "All surplus figures shown are analytical estimates comparing historical orders & prepared batch targets."
        ),
        "recommendations": recommendations,
        "recent_wastage_logs": [
            {
                "id": w.id,
                "food_item_id": w.food_item_id,
                "food_item_name": w.food_item.name if w.food_item else f"Item #{w.food_item_id}",
                "record_date": w.record_date.isoformat(),
                "prepared_qty": w.prepared_qty,
                "ordered_qty": w.ordered_qty,
                "estimated_surplus_qty": w.estimated_surplus_qty,
                "recorded_wastage_qty": w.recorded_wastage_qty,
                "is_measured": w.is_measured,
                "is_sample_data": w.is_sample_data,
                "notes": w.notes,
            }
            for w in wastage_rows[:30]
        ],
    }
