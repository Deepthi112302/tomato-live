from redis import Redis
from rq import Queue

from app.core.database import SessionLocal
from app.services.dispatch_service import create_rider_offer


import os

redis_conn = Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0")
)

dispatch_queue = Queue(
    "dispatch",
    connection=redis_conn
)


def process_order_dispatch(order_id: int):
    db = SessionLocal()

    try:
        offer = create_rider_offer(db, order_id)

        if offer:
            return {
                "success": True,
                "offer_id": offer.id,
                "rider_id": offer.rider_id
            }

        return {
            "success": False,
            "message": "No eligible rider found"
        }

    finally:
        db.close()


def enqueue_dispatch(order_id: int):
    return dispatch_queue.enqueue(
        process_order_dispatch,
        order_id,
        job_timeout=30
    )
