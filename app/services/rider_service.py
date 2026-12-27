
from datetime import datetime, timezone, timedelta

from sqlalchemy.orm import Session

from app.models.rider_location import RiderLocation


def mark_offline_riders(db: Session):
    current_time = datetime.now(timezone.utc)
    offline_threshold = current_time - timedelta(seconds=60)

    riders = db.query(RiderLocation).filter(
        RiderLocation.is_available == True,
        RiderLocation.last_updated < offline_threshold
    ).all()

    for rider in riders:
        rider.is_available = False

    db.commit()

    return len(riders)
