import json
import os
from dotenv import load_dotenv

load_dotenv()
import hmac
import hashlib
import time
from dotenv import load_dotenv

load_dotenv()

from fastapi import APIRouter, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from sqlalchemy.orm import Session
from fastapi import Depends
from app.models.order import Order
from app.models.payment import Payment


router = APIRouter(prefix="/api/payments", tags=["Payments"])

PAYMENT_WEBHOOK_SECRET = os.getenv(
    "PAYMENT_WEBHOOK_SECRET",
    "whsec_aiopen_r2_test"
)

def process_payment(raw_body: bytes, x_signature: str, db: Session):

# Extract timestamp and signature
        try:
            signature_parts = dict(
                part.split("=", 1)
                for part in x_signature.split(",")
            )
            timestamp = signature_parts["t"]
            received_signature = signature_parts["v1"]

        except (ValueError, KeyError):
            raise HTTPException(
                status_code=400,
                detail="Invalid signature header"
            )

        if not timestamp.isdigit():
            raise HTTPException(
                status_code=400,
                detail="Invalid timestamp"
            )

        if abs(int(time.time()) - int(timestamp)) > 300:
            raise HTTPException(
                status_code=401,
                detail="Webhook timestamp expired"
            )

        # Verify HMAC signature
        signed_payload = timestamp.encode() + b"." + raw_body

        expected_signature = hmac.new(
            PAYMENT_WEBHOOK_SECRET.encode(),
            signed_payload,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            expected_signature,
            received_signature
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid webhook signature"
            )

        # Parse payload
        try:
            event = json.loads(raw_body)
            event_id = event["id"]
            event_type = event["type"]
            order_id = int(event["data"]["order_id"])
            amount = float(event["data"]["amount"])

        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            raise HTTPException(
                status_code=400,
                detail="Invalid webhook payload"
            )

        if event_type != "payment.succeeded":
            raise HTTPException(
                status_code=400,
                detail="Unsupported payment event"
            )

        # Prevent duplicate events
        existing_payment = db.query(Payment).filter(
            Payment.event_id == event_id
        ).first()

        if existing_payment:
            raise HTTPException(
                status_code=409,
                detail="Webhook event already processed"
            )

        order = db.query(Order).filter(
            Order.id == order_id
        ).first()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        if round(amount, 2) != round(order.total_amount, 2):
            raise HTTPException(
                status_code=400,
                detail="Payment amount mismatch"
            )

        payment = Payment(
            order_id=order_id,
            event_id=event_id,
            amount=amount,
            status="PAID"
        )

        db.add(payment)

        if order.status in ["CREATED", "PLACED"]:
            order.status = "ACCEPTED"

        try:
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Payment processing conflict"
            )

        return {
            "message": "Payment processed successfully",
            "event_id": event_id,
            "order_id": order_id,
            "payment_status": "PAID",
            "order_status": order.status
        }


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    x_signature: str = Header(..., alias="X-Signature"),
    db: Session = Depends(get_db)
):
    raw_body = await request.body()

    return await run_in_threadpool(
        process_payment,
        raw_body,
        x_signature,
        db
    )
