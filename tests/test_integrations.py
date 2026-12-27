import hashlib
import hmac
import json
import time
from datetime import datetime, timezone, timedelta

from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.models.user import User
from app.models.restaurant import Restaurant
from app.models.order import Order
from app.models.payment import Payment
from app.models.rider_offer import RiderOffer


SECRET = "whsec_aiopen_r2_test"


def setup_data(client):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)

    customer = User(
        name="Test Customer",
        email="integration_customer@test.com",
        password_hash="test",
        role="customer"
    )

    rider = User(
        name="Test Rider",
        email="integration_rider@test.com",
        password_hash="test",
        role="rider"
    )

    restaurant = Restaurant(
        name="Integration Restaurant",
        latitude=12.9710,
        longitude=77.5940
    )

    db.add_all([customer, rider, restaurant])
    db.flush()

    order = Order(
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        item_name="Integration Meal",
        quantity=1,
        total_amount=150,
        status="PLACED"
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    return generator, db, customer, rider, order


def auth_header(user_id):
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


def signed_webhook(event):
    body = json.dumps(event, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))

    signature = hmac.new(
        SECRET.encode(),
        timestamp.encode() + b"." + body,
        hashlib.sha256
    ).hexdigest()

    headers = {
        "X-Signature": f"t={timestamp},v1={signature}",
        "Content-Type": "application/json"
    }

    return body, headers


def test_valid_payment_webhook(client):
    generator, db, customer, rider, order = setup_data(client)

    try:
        event = {
            "id": "integration_event_1",
            "type": "payment.succeeded",
            "data": {
                "order_id": order.id,
                "amount": 150
            }
        }

        body, headers = signed_webhook(event)

        response = client.post(
            "/api/payments/webhook",
            content=body,
            headers=headers
        )

        assert response.status_code == 200
        assert response.json()["payment_status"] == "PAID"

        db.refresh(order)
        assert order.status == "ACCEPTED"

        payment = db.query(Payment).filter(
            Payment.event_id == "integration_event_1"
        ).first()

        assert payment is not None
        assert payment.status == "PAID"
    finally:
        db.close()
        generator.close()


def test_invalid_payment_signature(client):
    generator, db, customer, rider, order = setup_data(client)

    try:
        event = {
            "id": "integration_event_2",
            "type": "payment.succeeded",
            "data": {
                "order_id": order.id,
                "amount": 150
            }
        }

        body = json.dumps(event).encode()

        response = client.post(
            "/api/payments/webhook",
            content=body,
            headers={
                "X-Signature": f"t={int(time.time())},v1=invalid"
            }
        )

        assert response.status_code == 401
    finally:
        db.close()
        generator.close()


def test_duplicate_payment_event_rejected(client):
    generator, db, customer, rider, order = setup_data(client)

    try:
        event = {
            "id": "integration_event_3",
            "type": "payment.succeeded",
            "data": {
                "order_id": order.id,
                "amount": 150
            }
        }

        body, headers = signed_webhook(event)

        first = client.post(
            "/api/payments/webhook",
            content=body,
            headers=headers
        )

        second = client.post(
            "/api/payments/webhook",
            content=body,
            headers=headers
        )

        assert first.status_code == 200
        assert second.status_code == 409
    finally:
        db.close()
        generator.close()


def test_rider_updates_own_location(client):
    generator, db, customer, rider, order = setup_data(client)

    try:
        response = client.post(
            f"/api/riders/{rider.id}/location",
            json={
                "latitude": 12.9716,
                "longitude": 77.5946
            },
            headers=auth_header(rider.id)
        )

        assert response.status_code == 200
        assert response.json()["rider_id"] == rider.id
        assert response.json()["is_available"] is True
    finally:
        db.close()
        generator.close()


def test_rider_cannot_update_another_riders_location(client):
    generator, db, customer, rider, order = setup_data(client)

    try:
        another_rider = User(
            name="Another Rider",
            email="another_rider@test.com",
            password_hash="test",
            role="rider"
        )
        db.add(another_rider)
        db.commit()
        db.refresh(another_rider)

        response = client.post(
            f"/api/riders/{another_rider.id}/location",
            json={
                "latitude": 12.9716,
                "longitude": 77.5946
            },
            headers=auth_header(rider.id)
        )

        assert response.status_code == 403
    finally:
        db.close()
        generator.close()


def test_rider_can_view_and_accept_offer(client):
    generator, db, customer, rider, order = setup_data(client)

    try:
        order.status = "READY"

        offer = RiderOffer(
            order_id=order.id,
            rider_id=rider.id,
            status="PENDING",
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=30)
        )

        db.add(offer)
        db.commit()
        db.refresh(offer)

        headers = auth_header(rider.id)

        offers_response = client.get(
            f"/api/riders/{rider.id}/offers",
            headers=headers
        )

        assert offers_response.status_code == 200
        assert any(
            item["offer_id"] == offer.id
            for item in offers_response.json()["offers"]
        )

        accept_response = client.post(
            f"/api/riders/{rider.id}/offers/{offer.id}/accept",
            headers=headers
        )

        assert accept_response.status_code == 200

        db.refresh(order)
        db.refresh(offer)

        assert order.rider_id == rider.id
        assert offer.status == "ACCEPTED"
    finally:
        db.close()
        generator.close()
