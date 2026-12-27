
from pydantic import BaseModel, Field


class RiderLocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class RiderLocationResponse(BaseModel):
    rider_id: int
    latitude: float
    longitude: float
    is_available: bool

from datetime import datetime
from typing import Optional


class RiderOfferResponse(BaseModel):
    id: int
    order_id: int
    rider_id: int
    status: str
    created_at: datetime
    expires_at: datetime
    accepted_at: Optional[datetime] = None

    class Config:
        from_attributes = True