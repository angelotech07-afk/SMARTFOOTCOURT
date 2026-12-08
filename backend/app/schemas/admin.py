from datetime import date
from typing import Optional
from pydantic import BaseModel, Field


class WastageRecordCreate(BaseModel):
    food_item_id: int
    record_date: date
    prepared_qty: int = Field(ge=0)
    ordered_qty: int = Field(ge=0)
    recorded_wastage_qty: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=500)
