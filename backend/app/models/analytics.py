from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DemandPrediction(Base):
    __tablename__ = "demand_predictions"
    __table_args__ = (
        Index("ix_demand_pred_item_date", "food_item_id", "target_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False)
    actual_historical_avg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    predicted_demand: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recommended_prep_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False, default="RandomForestRegressor")
    mae_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rmse_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_based_on_sample_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    food_item: Mapped["FoodItem"] = relationship()


class FoodWastageRecord(Base):
    __tablename__ = "food_wastage_records"
    __table_args__ = (
        Index("ix_wastage_item_date", "food_item_id", "record_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("food_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    record_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    prepared_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ordered_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_surplus_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recorded_wastage_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_measured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    food_item: Mapped["FoodItem"] = relationship()
