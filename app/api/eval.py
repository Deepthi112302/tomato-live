import os
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.restaurant import Restaurant
from app.models.rider_location import RiderLocation
from app.core.security import hash_password, create_access_token

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class NearLocation(BaseModel):
    lat: float
    lng: float


class EvalActorsRequest(BaseModel):
    riders: int = Field(ge=0, le=500)
    restaurants: int = Field(ge=0, le=100)
    customers: int = Field(ge=0, le=500)
    near: NearLocation
    rider_capacity: int = Field(default=2, ge=1)


@router.post("/actors")
def create_eval_actors(
    data: EvalActorsRequest,
    db: Session = Depends(get_db)
):
    if os.getenv("ENABLE_EVAL_ENDPOINTS", "false").lower() != "true":
        raise HTTPException(
            status_code=404,
            detail="Evaluation endpoint is disabled"
        )

    result = {
        "riders": [],
        "restaurants": [],
        "customers": []
    }

    try:
        actor_groups = [
            ("customer", data.customers, "customers"),
            ("restaurant", data.restaurants, "restaurants"),
            ("rider", data.riders, "riders")
        ]

        for role, count, result_key in actor_groups:
            for index in range(count):
                unique_id = uuid.uuid4().hex

                user = User(
                    name=f"Eval {role.title()} {index + 1}",
                    email=f"eval_{role}_{unique_id}@tomato.test",
                    password_hash=hash_password(uuid.uuid4().hex),
                    role=role,
                    is_active=True
                )

                db.add(user)
                db.flush()

                token = create_access_token({
                    "sub": str(user.id)
                })

                actor = {
                    "id": user.id,
                    "email": user.email,
                    "token": token
                }

                if role == "restaurant":
                    restaurant = Restaurant(
                        name=user.name,
                        latitude=data.near.lat,
                        longitude=data.near.lng
                    )
                    db.add(restaurant)
                    db.flush()

                    actor["restaurant_id"] = restaurant.id

                elif role == "rider":
                    actor["capacity"] = data.rider_capacity
                    location = RiderLocation(
                        rider_id=user.id,
                        latitude=data.near.lat,
                        longitude=data.near.lng,
                        is_available=True
                    )
                    db.add(location)

                result[result_key].append(actor)

        db.commit()

        result["rider_capacity"] = data.rider_capacity

        return result

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create evaluation actors"
        )