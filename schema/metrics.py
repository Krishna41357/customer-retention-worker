from datetime import date
from decimal import Decimal

from sqlalchemy import Numeric
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class DailyMetrics(Base):
    """One row per day. Column names match what services/metrics.py returns."""
    __tablename__ = "metrics"

    # The date is the key, so a day can't be saved twice
    metric_date: Mapped[date] = mapped_column(primary_key=True)

    # From get_churn. A percent is empty when there was nobody to measure
    buying_at_start: Mapped[int]
    churned: Mapped[int]
    churn_percent: Mapped[float | None]
    retention_percent: Mapped[float | None]
    lost_at_start: Mapped[int]
    won_back: Mapped[int]
    win_back_percent: Mapped[float | None]
    new_customers: Mapped[int]

    # From get_recovery
    contacted: Mapped[int]
    recovered_so_far: Mapped[int]
    recovered_revenue: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    finished_30_days: Mapped[int]
    finished_and_recovered: Mapped[int]
    recovery_percent: Mapped[float | None]
