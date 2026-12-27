from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.order import Order
from app.models.rider_location import RiderLocation


router = APIRouter(prefix="/api/support", tags=["AI Support"])


class SupportRequest(BaseModel):
    order_id: int
    question: str


# TOOL 1: Retrieve real order information
def get_order_tool(db: Session, order_id: int):
    return db.query(Order).filter(Order.id == order_id).first()


# TOOL 2: Retrieve real rider location
def get_rider_location_tool(db: Session, rider_id: int):
    return db.query(RiderLocation).filter(
        RiderLocation.rider_id == rider_id
    ).first()


# TOOL 3: Classify the operational delay reason
def classify_delay_tool(order, rider_location):
    status = order.status.upper()

    if status == "PLACED":
        return "Payment is pending or the order is awaiting payment confirmation."

    if status == "ACCEPTED":
        return "Order has been accepted and is awaiting preparation."

    if status == "READY" and order.rider_id is None:
        return "Order is ready but rider assignment is pending."

    if status == "READY" and order.rider_id is not None:
        return "Order is ready and waiting for rider pickup."

    if status == "PICKED_UP":
        if rider_location is None:
            return "Rider location is unavailable."
        return "Order is in transit to the customer."

    if status == "DELIVERED":
        return "Order has already been delivered."

    if status == "CANCELLED":
        return "Order has been cancelled."

    return "Delay reason cannot be determined from available data."

@router.post("/ask")
def ask_support(
    request: SupportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Call the order lookup tool
    order = get_order_tool(db, request.order_id)

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if current_user.role != "admin" and order.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    rider_location = None

    if order.rider_id:
        # Call the rider location tool
        rider_location = get_rider_location_tool(db, order.rider_id)

    question = request.question.lower()

    if "where" in question or "status" in question:
        answer = f"Your order is currently {order.status}."

        if rider_location:
            answer += (
                f" Rider's last known location: "
                f"latitude {rider_location.latitude}, "
                f"longitude {rider_location.longitude}."
            )

    elif "late" in question or "delay" in question or "why" in question:
        # Call the delay classification tool
        reason = classify_delay_tool(order, rider_location)
        answer = f"Current order status: {order.status}. {reason}"

    else:
        answer = (
            f"Your order status is {order.status}. "
            "Ask where your order is or why it is delayed."
        )

    return {
        "order_id": order.id,
        "answer": answer,
        "source": "live_order_database"
    }