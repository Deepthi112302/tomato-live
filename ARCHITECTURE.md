# Tomato Live - Architecture

## 1. Overview

Tomato Live is a food-delivery backend built with FastAPI. It manages customers, restaurants, riders, orders, payments, rider dispatch and live tracking.

## 2. Architecture Diagram

```text
Customer / Restaurant / Rider
             |
             v
        FastAPI API
             |
     +-------+-------+
     |       |       |
     v       v       v
   Auth    Orders  Payments
             |
             v
         SQLAlchemy
             |
             v
          SQLite
             |
       Order READY
             |
             v
        Redis Queue
             |
             v
          RQ Worker
             |
             v
      Dispatch Service
             |
             v
       Rider Offers
             |
             v
       Rider Accepts
             |
             v
      Order Assignment
             |
             v
       SSE Tracking
```

## 3. Main Components

### API Layer
FastAPI exposes endpoints for authentication, customers, restaurants, riders, orders, payments, evaluation and support.

### Authentication
JWT tokens authenticate users. Role-based access controls restrict customer, restaurant and rider operations.

### Database
SQLAlchemy manages database operations. SQLite is used for local development and the current live deployment.

### Payment Processing
The payment webhook verifies HMAC-SHA256 signatures, validates timestamps and payment details, and prevents duplicate event processing.

### Dispatch
When an order becomes READY, a dispatch job is placed in Redis through RQ.

The dispatch service selects eligible riders based on:
- Rider availability.
- Recent location updates.
- Distance from the restaurant.
- Remaining order capacity.

Rider offers expire after 30 seconds. A database constraint helps prevent multiple pending offers for the same order.

### Live Tracking
Server-Sent Events (SSE) allow clients to receive order tracking updates.

## 4. Data Model

Main entities:

- User: authentication, email and role.
- Restaurant: restaurant details and location.
- Order: customer, restaurant, status and assigned rider.
- RiderLocation: rider coordinates and availability.
- RiderOffer: dispatch offer, expiry and acceptance status.
- Payment: payment status and associated order.
- WebhookEvent: processed payment event identifiers.
- Support: operational support records.

Relationships:
- A customer can create multiple orders.
- A restaurant can receive multiple orders.
- An order can have multiple historical rider offers.
- An order can have an associated payment.
- A rider can receive multiple offers and accept orders within capacity.

## 5. Dispatch
## Dispatch Workflow

1. Customer creates an order.
2. Payment is verified.
3. Restaurant updates the order to READY.
4. API queues a dispatch job in Redis.
5. RQ worker executes the dispatch service.
6. Eligible riders are evaluated by distance, location freshness and capacity.
7. An offer is created for a suitable rider.
8. Rider accepts the offer.
9. The order is assigned to the rider.
10. Tracking updates are made available through SSE.

## 6. Design Decisions and Trade-offs

### FastAPI
Chosen for request validation and automatic OpenAPI documentation.

### SQLite
Chosen for simple development and evaluation. PostgreSQL would be more suitable for high-concurrency production workloads.

### Redis and RQ
Chosen to separate background dispatch work from API request handling.

### Server-Sent Events
Chosen for one-way live tracking updates from server to client.

### HMAC Webhook Verification
Used to authenticate payment events and prevent replay through timestamp validation.

### Database Constraints
Used to protect important dispatch rules, including one pending offer per order.

## 7. Scalability Considerations

For production deployment:
- Replace SQLite with PostgreSQL.
- Run API and background workers as separate scalable services.
- Use durable Redis configuration and queue monitoring.
- Add retry handling and a transactional outbox for reliable job delivery.
- Add observability, structured logs and metrics.
- Use persistent location storage and geospatial indexing for larger rider populations.

## 8. Deployment Status

The FastAPI API is deployed on Render.

The current free deployment does not run a separate RQ worker. Therefore, automatic rider dispatch is locally tested but not verified in the live deployment.

The live deployment uses SQLite, so database persistence across redeployments is not guaranteed.
