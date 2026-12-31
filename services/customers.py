import re
from datetime import datetime, timezone
from statistics import median

from sqlalchemy import func

from schema.customers import Customer
from schema.orders import Order


def clean_phone(phone):
    digits = re.sub(r"[^0-9]", "", phone)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10:
        raise ValueError("Phone number must have 10 digits")
    return digits


def get_customer(db, customer_id):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise ValueError("Customer not found")
    return customer


def get_status(days_since_last_order, usual_gap):
    # usual_gap is the customer's normal number of days between orders, None if unknown
    if usual_gap and days_since_last_order < 1.5 * usual_gap:
        return "active"  # Still within their normal habit
    if days_since_last_order >= 30:
        return "inactive"
    return "at_risk" if usual_gap else "active"


def get_usual_gap(order_dates):
    # The middle gap, so one long break doesn't change the customer's normal habit
    days = sorted({ordered_at.date() for ordered_at in order_dates})
    gaps = [(later - earlier).days for earlier, later in zip(days, days[1:])]
    return median(gaps) if gaps else None


def get_all_statuses(db, as_of=None):
    """Status of every customer who has ordered, opted out or not. as_of gives a past date."""
    query = (
        db.query(
            Customer.customer_id,
            Customer.opted_out,
            func.max(Order.ordered_at).label("last_order"),
            func.array_agg(Order.ordered_at).label("order_dates"),
        )
        .join(Order)
        .group_by(Customer.customer_id)
        .order_by(func.max(Order.ordered_at).desc())  # Most recently lost first
    )
    if as_of is not None:
        query = query.filter(Order.ordered_at <= as_of)  # Later orders hadn't happened yet

    now = as_of or datetime.now(timezone.utc)
    result = []
    for row in query.all():
        days = (now - row.last_order).days
        result.append({
            "customer_id": row.customer_id,
            "days_since_last_order": days,
            "status": get_status(days, get_usual_gap(row.order_dates)),
            "opted_out": row.opted_out,
        })
    return result


def get_customers_to_contact(db):
    return [
        {key: c[key] for key in ("customer_id", "days_since_last_order", "status")}
        for c in get_all_statuses(db)
        if c["status"] != "active" and not c["opted_out"]
    ]


def opt_out(db, customer_id):
    get_customer(db, customer_id).opted_out = True
