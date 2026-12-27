import concurrent.futures
import hashlib
import hmac
import json
import time
import uuid
import os
from dotenv import load_dotenv

load_dotenv()

from datetime import datetime, timezone

import httpx

BASE_URL = "http://127.0.0.1:8000"
WEBHOOK_SECRET = os.getenv(
    "PAYMENT_WEBHOOK_SECRET",
    "whsec_aiopen_r2_test"
)

RIDER_COUNT = 100
CUSTOMER_COUNT = 300
ORDER_COUNT = 300
WORKERS = 20

client = httpx.Client(timeout=120)


def request(method, path, **kwargs):
    return client.request(method, BASE_URL + path, **kwargs)


def main():
    start = time.time()

    print("Creating evaluation actors...")

    response = request(
        "POST",
        "/api/eval/actors",
        json={
            "riders": RIDER_COUNT,
            "restaurants": 1,
            "customers": CUSTOMER_COUNT,
            "near": {"lat": 12.9710, "lng": 77.5940},
            "rider_capacity": 2,
        },
    )
    response.raise_for_status()
    actors = response.json()

    customers = actors["customers"]
    restaurant = actors["restaurants"][0]
    riders = actors["riders"]

    print(
        f"Created {len(customers)} customers, "
        f"{len(riders)} riders, 1 restaurant"
    )

    def create_order(index):
        customer = customers[index]
        return request(
            "POST",
            "/api/orders/",
            headers={
                "Authorization": f"Bearer {customer['token']}",
                "Idempotency-Key": f"load-{uuid.uuid4().hex}",
            },
            json={
                "restaurant_id": restaurant["restaurant_id"],
                "item_name": f"Load Test Meal {index + 1}",
                "quantity": 1,
                "total_amount": 100.0,
                "delivery_latitude": 12.9715,
                "delivery_longitude": 77.5945,
            },
        )

    print("Creating 300 orders...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        order_responses = list(pool.map(create_order, range(ORDER_COUNT)))

    orders = []
    failures = []

    for index, response in enumerate(order_responses):
        if response.status_code == 201:
            orders.append(response.json())
        else:
            failures.append(
                f"Order {index + 1}: {response.status_code} {response.text}"
            )

    print(f"Orders created: {len(orders)}/{ORDER_COUNT}")

    def pay_order(order):
        timestamp = str(int(time.time()))
        event = {
            "id": f"evt_{uuid.uuid4().hex}",
            "type": "payment.succeeded",
            "data": {
                "order_id": order["id"],
                "amount": 100.0,
            },
        }

        body = json.dumps(event, separators=(",", ":")).encode()
        signed = timestamp.encode() + b"." + body
        signature = hmac.new(
            WEBHOOK_SECRET.encode(),
            signed,
            hashlib.sha256,
        ).hexdigest()

        return request(
            "POST",
            "/api/payments/webhook",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Signature": f"t={timestamp},v1={signature}",
            },
        )

    print("Processing payment webhooks...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        payment_responses = list(pool.map(pay_order, orders))

    accepted_orders = []

    for order, response in zip(orders, payment_responses):
        if response.status_code == 200:
            accepted_orders.append(order)
        else:
            failures.append(
                f"Payment order {order['id']}: "
                f"{response.status_code} {response.text}"
            )

    print(f"Payments successful: {len(accepted_orders)}/{len(orders)}")
    def refresh_rider_location(rider):
        return request(
            "POST",
            f"/api/riders/{rider['id']}/location",
            headers={
                "Authorization": f"Bearer {rider['token']}",
            },
            json={
                "latitude": 12.9710,
                "longitude": 77.5940,
            },
        )

    print("Refreshing rider locations...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        location_responses = list(
            pool.map(refresh_rider_location, riders)
        )

    for response in location_responses:
        response.raise_for_status()

    print(f"Rider locations refreshed: {len(location_responses)}")

    def mark_ready(order):
        return request(
            "POST",
            f"/api/orders/{order['id']}/status",
            headers={
                "Authorization": f"Bearer {restaurant['token']}",
            },
            json={"status": "READY"},
        )

    print("Marking paid orders READY and triggering dispatch...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        ready_responses = list(pool.map(mark_ready, accepted_orders))

    ready_count = sum(r.status_code == 200 for r in ready_responses)

    for order, response in zip(accepted_orders, ready_responses):
        if response.status_code != 200:
            failures.append(
                f"READY order {order['id']}: "
                f"{response.status_code} {response.text}"
            )

    elapsed = time.time() - start

    print("\n========== LOAD TEST RESULTS ==========")
    print(f"Customers: {len(customers)}")
    print(f"Riders: {len(riders)}")
    print(f"Orders created: {len(orders)}")
    print(f"Payments successful: {len(accepted_orders)}")
    print(f"Orders marked READY: {ready_count}")
    print(f"Failures: {len(failures)}")
    print(f"Elapsed time: {elapsed:.2f} seconds")
    print(f"Target (300 orders within 120 sec): {'PASS' if len(orders) == ORDER_COUNT and elapsed <= 120 else 'NOT MET'}")

    if failures:
        print("\nFirst 10 failures:")
        for failure in failures[:10]:
            print(failure)

    print("=======================================")

    client.close()


if __name__ == "__main__":
    main()
