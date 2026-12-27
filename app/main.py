from fastapi import FastAPI

from app.core.database import Base, engine
from app.models.user import User
from app.models.order import Order
from app.models.rider_location import RiderLocation
from app.api.payments import router as payments_router
from app.api.support import router as support_router
from app.api.eval import router as eval_router
from app.api.auth import router as auth_router
from app.api.order import router as orders_router
from app.api.riders import router as riders_router
from app.models.rider_offer import RiderOffer
from app.models.restaurant import Restaurant
from app.models.payment import Payment

# Create database tables
Base.metadata.create_all(bind=engine)


# Create FastAPI application
app = FastAPI(
    title="Tomato Live",
    description="Food delivery order dispatch and live tracking backend",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Tomato Live API",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# Register API routes
app.include_router(auth_router)
app.include_router(orders_router)
app.include_router(riders_router)
app.include_router(payments_router)
app.include_router(support_router)
app.include_router(eval_router)

