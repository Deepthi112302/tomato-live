from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone, timedelta
from math import radians, sin, cos, sqrt, atan2
import os

from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.restaurant import Restaurant
from app.models.rider_location import RiderLocation
from app.models.rider_offer import RiderOffer

RIDER_CAPACITY = int(os.getenv("RIDER_CAPACITY", "2"))


def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in kilometres."""
    earth_radius = 6371

    lat1, lon1, lat2, lon2 = map(
        radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    )

    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return earth_radius * c


def create_rider_offer(db: Session, order_id: int):
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        print(f"DISPATCH DEBUG: Order {order_id} not found")
        return None

    if order.status != "READY" or order.rider_id is not None:
        print(
            f"DISPATCH DEBUG: Order {order_id} not eligible. "
            f"status={order.status}, rider_id={order.rider_id}"
        )
        return None

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == order.restaurant_id
    ).first()

    if not restaurant:
        print(f"DISPATCH DEBUG: Restaurant not found for order {order_id}")
        return None

    current_time = datetime.now(timezone.utc)

    db.query(RiderOffer).filter(
        RiderOffer.order_id == order.id,
        RiderOffer.status == "PENDING",
        RiderOffer.expires_at <= current_time
    ).update({"status": "EXPIRED"})

    db.commit()

    existing_offer = db.query(RiderOffer).filter(
        RiderOffer.order_id == order.id,
        RiderOffer.status == "PENDING",
        RiderOffer.expires_at > current_time
    ).first()

    if existing_offer:
        print(
            f"DISPATCH DEBUG: Existing offer {existing_offer.id} "
            f"for order {order_id}"
        )
        return existing_offer

    stale_time = current_time - timedelta(seconds=60)

    riders = db.query(RiderLocation).filter(
        RiderLocation.is_available == True,
        RiderLocation.last_updated >= stale_time
    ).all()

    all_riders = db.query(RiderLocation).all()

    for rider in all_riders:
        print(
            f"DISPATCH DEBUG: Rider {rider.rider_id}, "
            f"available={rider.is_available}, "
            f"last_updated={rider.last_updated}, "
            f"stale_time={stale_time}"
        )

    print(f"DISPATCH DEBUG: Fresh eligible locations: {len(riders)}")

    nearest_rider = None
    shortest_distance = float("inf")

    for rider in riders:
        active_orders = db.query(Order).filter(
            Order.rider_id == rider.rider_id,
            Order.status.in_([
                "ACCEPTED",
                "PREPARING",
                "READY",
                "PICKED_UP"
            ])
        ).count()

        print(
            f"DISPATCH DEBUG: Rider {rider.rider_id}, "
            f"active_orders={active_orders}, capacity={RIDER_CAPACITY}"
        )

        if active_orders >= RIDER_CAPACITY:
            continue

        distance = calculate_distance(
            restaurant.latitude,
            restaurant.longitude,
            rider.latitude,
            rider.longitude
        )

        print(
            f"DISPATCH DEBUG: Rider {rider.rider_id}, "
            f"distance={distance:.2f} km"
        )

        if distance <= 5 and distance < shortest_distance:
            shortest_distance = distance
            nearest_rider = rider

    if not nearest_rider:
        print(f"DISPATCH DEBUG: No eligible rider for order {order_id}")
        return None

    print(
        f"DISPATCH DEBUG: Selected rider {nearest_rider.rider_id} "
        f"for order {order_id}, distance={shortest_distance:.2f} km"
    )

    offer = RiderOffer(
        order_id=order.id,
        rider_id=nearest_rider.rider_id,
        status="PENDING",
        expires_at=current_time + timedelta(seconds=30)
    )

    db.add(offer)

    try:
        db.commit()
        db.refresh(offer)
        print(f"DISPATCH DEBUG: Created offer {offer.id}")
        return offer

    except IntegrityError:
        db.rollback()

        return db.query(RiderOffer).filter(
            RiderOffer.order_id == order.id,
            RiderOffer.status == "PENDING",
            RiderOffer.expires_at > current_time
        ).first()
