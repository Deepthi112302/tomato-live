import os
from app.models.order import Order
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.rider_location import RiderLocation
from app.schemas.rider import (
    RiderLocationUpdate,
    RiderLocationResponse
)
from app.models.rider_offer import RiderOffer
from app.schemas.rider import RiderOfferResponse

router = APIRouter(prefix="/api/riders", tags=["Riders"])


@router.post("/{rider_id}/location", response_model=RiderLocationResponse)
def update_rider_location(
    rider_id: int,
    location_data: RiderLocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "rider" or current_user.id != rider_id:
        raise HTTPException(
            status_code=403,
            detail="Only the rider can update their own location"
        )

    location = db.query(RiderLocation).filter(
        RiderLocation.rider_id == rider_id
    ).first()

    if location:
        location.latitude = location_data.latitude
        location.longitude = location_data.longitude
        location.is_available = True
        location.last_updated = datetime.now(timezone.utc)
    else:
        location = RiderLocation(
            rider_id=rider_id,
            latitude=location_data.latitude,
            longitude=location_data.longitude,
            is_available=True,
            last_updated=datetime.now(timezone.utc)
        )
        db.add(location)

    db.commit()
    db.refresh(location)

    return {
        "rider_id": location.rider_id,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "is_available": location.is_available
    }

@router.get("/{rider_id}/offers")
def get_rider_offers(
    rider_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "rider" or current_user.id != rider_id:
        raise HTTPException(
            status_code=403,
            detail="You can only view your own offers"
        )

    current_time = datetime.now(timezone.utc)

    # Mark expired offers.
    db.query(RiderOffer).filter(
        RiderOffer.rider_id == rider_id,
        RiderOffer.status == "PENDING",
        RiderOffer.expires_at <= current_time
    ).update({"status": "EXPIRED"})

    db.commit()

    # Return only active pending offers.
    offers = db.query(RiderOffer).filter(
        RiderOffer.rider_id == rider_id,
        RiderOffer.status == "PENDING",
        RiderOffer.expires_at > current_time
    ).all()

    return {
        "offers": [
            {
                "offer_id": offer.id,
                "order_id": offer.order_id
            }
            for offer in offers
        ]
    }

@router.post("/{rider_id}/offers/{offer_id}/accept")
def accept_rider_offer(
    rider_id: int,
    offer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "rider" or current_user.id != rider_id:
        raise HTTPException(
            status_code=403,
            detail="You can only accept your own offers"
        )

    current_time = datetime.now(timezone.utc)
    capacity = int(os.getenv("RIDER_CAPACITY", "2"))

    try:
        offer = db.query(RiderOffer).filter(
            RiderOffer.id == offer_id,
            RiderOffer.rider_id == rider_id,
            RiderOffer.status == "PENDING",
            RiderOffer.expires_at > current_time
        ).first()

        if not offer:
            raise HTTPException(
                status_code=409,
                detail="Offer is unavailable, expired, or already accepted"
            )

        active_orders = db.query(Order).filter(
            Order.rider_id == rider_id,
            Order.status.in_(["ACCEPTED", "PREPARING", "READY", "PICKED_UP"])
        ).count()

        if active_orders >= capacity:
            raise HTTPException(
                status_code=409,
                detail="Rider has reached maximum delivery capacity"
            )

        # Atomically claim the order only if it is still unassigned.
        claimed = db.query(Order).filter(
            Order.id == offer.order_id,
            Order.status == "READY",
            Order.rider_id.is_(None)
        ).update(
            {"rider_id": rider_id},
            synchronize_session=False
        )

        if claimed != 1:
            raise HTTPException(
                status_code=409,
                detail="Order is not available for assignment"
            )

        # Accept only an offer that is still pending and unexpired.
        accepted = db.query(RiderOffer).filter(
            RiderOffer.id == offer_id,
            RiderOffer.rider_id == rider_id,
            RiderOffer.status == "PENDING",
            RiderOffer.expires_at > current_time
        ).update(
            {
                "status": "ACCEPTED",
                "accepted_at": current_time
            },
            synchronize_session=False
        )

        if accepted != 1:
            raise HTTPException(
                status_code=409,
                detail="Offer is no longer available"
            )

        db.commit()

        return {
            "message": "Delivery offer accepted successfully",
            "rider_id": rider_id,
            "offer_id": offer_id,
            "order_id": offer.order_id
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not accept delivery offer"
        )
