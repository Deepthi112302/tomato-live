
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class OrderCreate(BaseModel):
    restaurant_id: int
    item_name: str = Field(min_length=2, max_length=200)
    quantity: int = Field(gt=0, le=20)
    total_amount: float = Field(gt=0)
    delivery_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    delivery_longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class OrderResponse(BaseModel):
    id: int
    customer_id: int
    restaurant_id: Optional[int]
    rider_id: Optional[int]
    item_name: str
    quantity: int
    total: float = Field(validation_alias="total_amount")
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class OrderStatusUpdate(BaseModel):
    status: str
