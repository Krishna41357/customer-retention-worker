from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base
from schema.customers import Customer


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[int] = mapped_column(primary_key=True)
    # Required: every order belongs to a customer, and every customer has a phone number
    customer_id: Mapped[int] = mapped_column(ForeignKey(Customer.customer_id))
    items: Mapped[str]
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # credit means the customer still has to pay
    paid_status: Mapped[str] = mapped_column(Enum("paid", "credit", name="paid_status"))
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
