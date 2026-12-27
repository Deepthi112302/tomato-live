import asyncio
import json
import hashlib
import math

from app.workers.dispatch_worker import enqueue_dispatch
from fastapi import Header
from sqlalchemy.exc import IntegrityError
from app.models.idempotency import IdempotencyRecord

from fastapi.responses import StreamingResponse
from app.core.database import SessionLocal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.order import Order
from app.models.rider_location import RiderLocation
from app.schemas.order import (
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate
)


def calculate_eta_minutes(rider_lat, rider_lng, delivery_lat, delivery_lng):
    earth_radius_km = 6371

    lat1 = math.radians(rider_lat)
    lat2 = math.radians(delivery_lat)
    delta_lat = math.radians(delivery_lat - rider_lat)
    delta_lng = math.radians(delivery_lng - rider_lng)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    distance_km = earth_radius_km * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1 - a)
    )

    estimated_road_distance = distance_km * 1.3
    average_speed_kmph = 20

    return max(1, math.ceil(
        estimated_road_distance / average_speed_kmph * 60
    ))


router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("/", response_model=OrderResponse, status_code=201)
def create_order(
    order_data: OrderCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "customer":
        raise HTTPException(
            status_code=403,
            detail="Only customers can create orders"
        )

    if not idempotency_key.strip():
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key cannot be empty"
        )

    request_data = json.dumps(
        order_data.model_dump(),
        sort_keys=True
    )

    request_hash = hashlib.sha256(
        request_data.encode()
    ).hexdigest()

    existing = db.query(IdempotencyRecord).filter(
        IdempotencyRecord.customer_id == current_user.id,
        IdempotencyRecord.idempotency_key == idempotency_key
    ).first()

    if existing:
        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key reused with different order details"
            )

        return db.query(Order).filter(
            Order.id == existing.order_id
        ).first()

    new_order = Order(
        customer_id=current_user.id,
        restaurant_id=order_data.restaurant_id,
        item_name=order_data.item_name,
        quantity=order_data.quantity,
        total_amount=order_data.total_amount,
        delivery_latitude=order_data.delivery_latitude,
        delivery_longitude=order_data.delivery_longitude,
        status="PLACED"
    )

    db.add(new_order)
    db.flush()

    record = IdempotencyRecord(
        customer_id=current_user.id,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        order_id=new_order.id
    )

    db.add(record)

    try:
        db.commit()
        db.refresh(new_order)
        return new_order

    except IntegrityError:
        db.rollback()

        existing = db.query(IdempotencyRecord).filter(
            IdempotencyRecord.customer_id == current_user.id,
            IdempotencyRecord.idempotency_key == idempotency_key
        ).first()

        if existing and existing.request_hash == request_hash:
            return db.query(Order).filter(
                Order.id == existing.order_id
            ).first()

        raise HTTPException(
            status_code=409,
            detail="Idempotency key conflict"
        )


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if current_user.role != "admin" and order.customer_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access this order"
        )

    return order


@router.post("/{order_id}/status", response_model=OrderResponse)
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    allowed_transitions = {
    "PLACED": ["CANCELLED"],
    "ACCEPTED": ["READY", "CANCELLED"],
    "READY": ["PICKED_UP"],
    "PICKED_UP": ["DELIVERED"],
    "DELIVERED": [],
    "CANCELLED": []
}

    new_status = status_data.status.upper()

    # Role-based order status permissions
    if current_user.role != "admin":
        permitted = False

        if new_status == "READY" and current_user.role == "restaurant":
            permitted = True

        elif (
            new_status in ["PICKED_UP", "DELIVERED"]
            and current_user.role == "rider"
            and order.rider_id == current_user.id
        ):
            permitted = True

        elif (
            new_status == "CANCELLED"
            and current_user.role == "customer"
            and order.customer_id == current_user.id
            and order.status == "PLACED"
        ):
            permitted = True

        if not permitted:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to perform this status update"
            )

    # Allow safe retries without changing the order again
    if order.status == new_status:
        if new_status == "READY":
            try:
                enqueue_dispatch(order.id)
            except Exception:
                pass
        return order

    if new_status not in allowed_transitions.get(order.status, []):
        raise HTTPException(
            status_code=409,
            detail=f"Invalid status transition: {order.status} to {new_status}"
        )

    order.status = new_status

    db.commit()
    db.refresh(order)

    if new_status == "READY":
        try:
            enqueue_dispatch(order.id)
        except Exception:
            pass

    return order

@router.get("/{order_id}/track")
async def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user)
):
    db = SessionLocal()

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        db.close()
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if current_user.role != "admin" and order.customer_id != current_user.id:
        db.close()
        raise HTTPException(
            status_code=403,
            detail="You cannot track this order"
        )

    async def event_stream():
        last_data = None

        try:
            while True:
                db.expire_all()

                order = db.query(Order).filter(
                    Order.id == order_id
                ).first()

                if not order:
                    break

                rider_location = None

                if order.rider_id:
                    rider_location = db.query(RiderLocation).filter(
                        RiderLocation.rider_id == order.rider_id
                    ).first()

                data = {
                    "order_id": order.id,
                    "status": order.status,
                    "rider_id": order.rider_id,
                    "rider_location": None,
                    "eta_minutes": None
                }

                if rider_location:
                    data["rider_location"] = {
                        "latitude": rider_location.latitude,
                        "longitude": rider_location.longitude,
                        "last_updated": (
                            rider_location.last_updated.isoformat()
                            if rider_location.last_updated else None
                        )
                    }

                    if (
                        order.delivery_latitude is not None
                        and order.delivery_longitude is not None
                    ):
                        data["eta_minutes"] = calculate_eta_minutes(
                            rider_location.latitude,
                            rider_location.longitude,
                            order.delivery_latitude,
                            order.delivery_longitude
                        )

                if data != last_data:
                    yield f"data: {json.dumps(data)}\n\n"
                    last_data = data

                if order.status in ["DELIVERED", "CANCELLED"]:
                    break

                await asyncio.sleep(2)

        finally:
            db.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream"
    )
