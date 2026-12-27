# Tomato Live

A food-delivery backend built using Python and FastAPI.

## Features
- JWT authentication and role-based access.
- Order creation and status management.
- Idempotent order creation.
- Rider location updates and availability.
- Nearest eligible rider dispatch using Redis and RQ.
- 30-second rider offer expiry.
- Rider offer acceptance and assignment.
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

## Installation and Setup

### Prerequisites
- Python 3.10+
- Redis Server
- pip

### 1. Clone the repository

    git clone <YOUR_REPOSITORY_URL>
    cd tomato-live

### 2. Create virtual environment

    python -m venv venv
    source venv/bin/activate

### 3. Install dependencies

    pip install -r requirements.txt

### 4. Start Redis

    sudo service redis-server start
    redis-cli ping

### 5. Start the API

    uvicorn app.main:app --reload

### 6. Start the dispatch worker

Open another terminal:

    cd tomato-live
    source venv/bin/activate
    rq worker dispatch

### 7. API documentation

http://127.0.0.1:8000/docs

### 8. Run tests

    pytest -v

## Database

SQLite is used for local development.
Database file: tomato_live.db

## Configuration

- RIDER_CAPACITY: Maximum active orders per rider (default: 2).
- SECRET_KEY: JWT signing secret.
- Payment webhook secret is currently configured in the application code.

## Implementation Notes

- Rider offers expire after 30 seconds.
- Riders are considered offline when their last location update is older than 60 seconds.
- Dispatch uses Redis and RQ.
- ETA is estimated using distance and assumed average speed.
- Support responses use database lookups and rule-based classification.

## Test Results

20 automated tests passed.