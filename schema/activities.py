from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base
from schema.customers import Customer


class Activity(Base):
    __tablename__ = "activities"

    activity_id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey(Customer.customer_id))
    action: Mapped[str]
    scenario: Mapped[str]
    why: Mapped[str]
    # Message text the owner approves, empty when the action sends nothing
    draft: Mapped[str | None]
    # Only for messages: apology, reassurance, question, information or check_in
    approach: Mapped[str | None]
    # Only for discounts, for example WELCOME5
    offer_code: Mapped[str | None]
    # planned, waiting_for_approval, needs_owner, sent, skipped, opted_out, opted_in,
    # rejected, cancelled, resolved or failed
    status: Mapped[str] = mapped_column(default="planned")
    # When the owner approved or rejected it, empty if the agent acted alone
    owner_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
