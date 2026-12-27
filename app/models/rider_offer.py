
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Index, text
from sqlalchemy.sql import func

from app.core.database import Base


class RiderOffer(Base):
    __tablename__ = "rider_offers"

    id = Column(Integer, primary_key=True, index=True)

    order_id = Column(
        Integer,
        ForeignKey("orders.id"),
        nullable=False
    )

    rider_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    status = Column(
        String(20),
        nullable=False,
        default="PENDING"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    accepted_at = Column(
        DateTime(timezone=True),
        nullable=True
    )


# Only one pending offer is allowed per order.
Index(
    "uq_one_pending_offer_per_order",
    RiderOffer.order_id,
    unique=True,
    sqlite_where=text("status = 'PENDING'")
)
