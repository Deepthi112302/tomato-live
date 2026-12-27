from datetime import datetime, timezone, timedelta

from app.models.user import User
from app.models.restaurant import Restaurant
from app.models.order import Order
from app.models.rider_location import RiderLocation
from app.services.dispatch_service import create_rider_offer


def setup_dispatch_data(client):
    from app.core.database import get_db
    from app.main import app

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)

    customer = User(
        name="Dispatch Customer",
        email="dispatch_customer@test.com",
        password_hash="test",
        role="customer"
    )
    rider1 = User(
        name="Dispatch Rider 1",
        email="dispatch_rider1@test.com",
        password_hash="test",
        role="rider"
    )
    rider2 = User(
        name="Dispatch Rider 2",
        email="dispatch_rider2@test.com",
        password_hash="test",
        role="rider"
    )

    restaurant = Restaurant(
        name="Test Restaurant",
        latitude=12.9710,
        longitude=77.5940
    )

    db.add_all([customer, rider1, rider2, restaurant])
    db.flush()

    order = Order(
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        item_name="Test Meal",
        quantity=1,
        total_amount=100,
        status="READY"
    )
    db.add(order)

    now = datetime.now(timezone.utc)

    location1 = RiderLocation(
        rider_id=rider1.id,
        latitude=12.9711,
        longitude=77.5941,
        is_available=True,
        last_updated=now
    )

    location2 = RiderLocation(
        rider_id=rider2.id,
        latitude=12.9720,
        longitude=77.5950,
        is_available=True,
        last_updated=now
    )

    db.add_all([location1, location2])
    db.commit()

    return db_generator, db, order, rider1, rider2


def test_dispatch_selects_nearest_rider(client):
    generator, db, order, rider1, rider2 = setup_dispatch_data(client)

    try:
        offer = create_rider_offer(db, order.id)

        assert offer is not None
        assert offer.rider_id == rider1.id
        assert offer.status == "PENDING"
    finally:
        db.close()
        generator.close()


def test_dispatch_ignores_stale_rider(client):
    generator, db, order, rider1, rider2 = setup_dispatch_data(client)

    try:
        db.query(RiderLocation).filter(
            RiderLocation.rider_id == rider1.id
        ).update({
            "last_updated": datetime.now(timezone.utc) - timedelta(seconds=120)
        })
        db.commit()

        offer = create_rider_offer(db, order.id)

        assert offer is not None
        assert offer.rider_id == rider2.id
    finally:
        db.close()
        generator.close()


def test_dispatch_rejects_non_ready_order(client):
    generator, db, order, rider1, rider2 = setup_dispatch_data(client)

    try:
        order.status = "ACCEPTED"
        db.commit()

        assert create_rider_offer(db, order.id) is None
    finally:
        db.close()
        generator.close()


def test_dispatch_rejects_already_assigned_order(client):
    generator, db, order, rider1, rider2 = setup_dispatch_data(client)

    try:
        order.rider_id = rider1.id
        db.commit()

        assert create_rider_offer(db, order.id) is None
    finally:
        db.close()
        generator.close()


def test_dispatch_does_not_exceed_capacity(client):
    generator, db, order, rider1, rider2 = setup_dispatch_data(client)

    try:
        from app.services import dispatch_service

        capacity = dispatch_service.RIDER_CAPACITY

        for number in range(capacity):
            active_order = Order(
                customer_id=order.customer_id,
                restaurant_id=order.restaurant_id,
                rider_id=rider1.id,
                item_name=f"Active Meal {number}",
                quantity=1,
                total_amount=100,
                status="ACCEPTED"
            )
            db.add(active_order)

        db.commit()

        offer = create_rider_offer(db, order.id)

        assert offer is not None
        assert offer.rider_id == rider2.id
    finally:
        db.close()
        generator.close()
