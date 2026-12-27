from app.core.database import SessionLocal
from app.models.restaurant import Restaurant
from app.main import app


def setup_customer_and_restaurant(client):
    register = client.post("/api/auth/register", json={
        "name": "Order Customer",
        "email": "order@test.com",
        "password": "TestPass@123"
    })
    assert register.status_code == 200

    login = client.post("/api/auth/login", json={
        "email": "order@test.com",
        "password": "TestPass@123"
    })
    assert login.status_code == 200

    # Insert restaurant into the test database through the
    # application's overridden database dependency.
    from app.core.database import get_db
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        restaurant = Restaurant(
            name="Test Restaurant",
            latitude=12.9710,
            longitude=77.5940
        )
        db.add(restaurant)
        db.commit()
        db.refresh(restaurant)
        restaurant_id = restaurant.id
    finally:
        db_generator.close()

    return login.json()["access_token"], restaurant_id


def test_create_order(client):
    token, restaurant_id = setup_customer_and_restaurant(client)

    response = client.post(
        "/api/orders/",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": "test-order-001"
        },
        json={
            "restaurant_id": restaurant_id,
            "item_name": "Veg Biryani",
            "quantity": 2,
            "total_amount": 300
        }
    )

    assert response.status_code == 201
    assert response.json()["status"] == "PLACED"
    assert response.json()["item_name"] == "Veg Biryani"


def test_same_key_same_payload_returns_original_order(client):
    token, restaurant_id = setup_customer_and_restaurant(client)

    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": "test-order-002"
    }
    payload = {
        "restaurant_id": restaurant_id,
        "item_name": "Paneer Biryani",
        "quantity": 1,
        "total_amount": 200
    }

    first = client.post("/api/orders/", headers=headers, json=payload)
    second = client.post("/api/orders/", headers=headers, json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]


def test_same_key_different_payload_returns_conflict(client):
    token, restaurant_id = setup_customer_and_restaurant(client)

    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": "test-order-003"
    }

    first = client.post("/api/orders/", headers=headers, json={
        "restaurant_id": restaurant_id,
        "item_name": "Veg Biryani",
        "quantity": 1,
        "total_amount": 150
    })

    second = client.post("/api/orders/", headers=headers, json={
        "restaurant_id": restaurant_id,
        "item_name": "Chicken Biryani",
        "quantity": 1,
        "total_amount": 250
    })

    assert first.status_code == 201
    assert second.status_code == 409


def test_order_creation_requires_authentication(client):
    response = client.post(
        "/api/orders/",
        headers={"Idempotency-Key": "test-order-004"},
        json={
            "restaurant_id": 1,
            "item_name": "Veg Biryani",
            "quantity": 1,
            "total_amount": 150
        }
    )

    assert response.status_code == 401
