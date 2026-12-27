# Tomato Live

A food-delivery backend built using Python, FastAPI, SQLAlchemy, Redis and RQ. It supports customer orders, payment verification, rider dispatch, offer management and live order tracking.

## Live Deployment

- API: https://tomato-live-0wov.onrender.com
- Swagger documentation: https://tomato-live-0wov.onrender.com/docs
- Health check: https://tomato-live-0wov.onrender.com/health
- GitHub: https://github.com/Deepthi112302/tomato-live

Note: The free Render deployment runs the API and an RQ background worker in the same service. Background job execution has been verified in the live environment, but successful rider offer creation and acceptance have not yet been fully verified live. The deployment uses SQLite, so its database may reset when the service is redeployed.

## Features

- JWT authentication and role-based access.
- Customer order creation and status management.
- Idempotent order creation.
- Rider location updates and availability.
- Nearest eligible rider selection.
- Redis and RQ background dispatch.
- Rider offer expiry and acceptance.
- Server-Sent Events (SSE) live order tracking.
- HMAC-SHA256 payment webhook verification.
- Database-backed operational support.
- Evaluation actor creation.

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Redis
- RQ
- JWT
- Pytest

## Local Installation and Setup

### Prerequisites

- Python 3.10+
- Redis Server
- pip

### 1. Clone the repository

    git clone https://github.com/Deepthi112302/tomato-live.git
    cd tomato-live

### 2. Create and activate a virtual environment

    python -m venv venv
    source venv/bin/activate

### 3. Install dependencies

    pip install -r requirements.txt

### 4. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

Set these variables:

    JWT_SECRET_KEY=your_secure_jwt_secret
    PAYMENT_WEBHOOK_SECRET=your_payment_webhook_secret
    REDIS_URL=redis://localhost:6379/0

Use your own secure values. Never commit `.env` or real secrets.

### 5. Start Redis

    sudo service redis-server start
    redis-cli ping

Expected response:

    PONG

### 6. Start the API

    uvicorn app.main:app --reload

### 7. Start the dispatch worker

Open another terminal:

    cd tomato-live
    source venv/bin/activate
    rq worker dispatch

### 8. Open API documentation

    http://127.0.0.1:8000/docs

### 9. Run automated tests

    pytest -v

## Configuration

- `JWT_SECRET_KEY`: Secret used for JWT authentication.
- `PAYMENT_WEBHOOK_SECRET`: Secret used for payment webhook signature verification.
- `REDIS_URL`: Redis connection URL.
- Rider capacity defaults to 2 unless configured otherwise.

## Dispatch and Tracking

- Eligible riders are selected using location, availability and capacity.
- Rider locations older than 60 seconds are treated as stale.
- Rider offers expire after 30 seconds.
- Redis and RQ handle background dispatch jobs.
- ETA is estimated using distance and an assumed average speed.
- SSE provides live order tracking updates.

## Test Results

### Automated local tests

- 20 tests passed.
- No test failures.

### Local load test

- 300 customers created.
- 100 riders created.
- 300 orders created.
- 300 payment webhooks processed successfully.
- 100 rider location refreshes completed.
- 300 dispatch jobs processed.
- 0 failed jobs reported by RQ.

### Live deployment checks

- Health endpoint: passed.
- Customer registration and login: passed.
- Order creation and retrieval: passed.
- Payment webhook signature verification and processing: passed.
- Rider authentication and offers endpoint: passed.
- Live automatic rider offer creation: not verified because the worker could not find the restaurant record for order 2.
- Live background worker: job execution verified.
-Live rider offer creation and acceptance: not fully verified.

## Test Accounts

Use the registration endpoint or the evaluation actor endpoint to create test accounts. Do not publish access tokens, passwords or other credentials in this repository.

## AI Usage Log

AI assistance was used during development for:
- Understanding implementation errors and debugging.
- Reviewing API behavior and authentication.
- Improving payment webhook verification.
- Testing dispatch and load-handling workflows.
- Reviewing project documentation.

All generated or suggested changes were reviewed and tested during development.
