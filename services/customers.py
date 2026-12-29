import re
from datetime import datetime, timezone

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
    # usual_gap is the customer's average days between orders, None if unknown
    if usual_gap and days_since_last_order < 1.5 * usual_gap:
        return "active"  # Still within their normal habit
    if days_since_last_order >= 30:
        return "inactive"
    return "at_risk" if usual_gap else "active"


def get_customers_to_contact(db):
    rows = (
        db.query(
            Customer.customer_id,
            func.min(Order.ordered_at).label("first_order"),
            func.max(Order.ordered_at).label("last_order"),
            func.count(Order.order_id).label("order_count"),
        )
        .join(Order)
        .filter(Customer.opted_out.is_(False))
        .group_by(Customer.customer_id)
        .order_by(func.max(Order.ordered_at).desc())  # Most recently lost first
        .all()
    )

    now = datetime.now(timezone.utc)
    result = []
    for row in rows:
        days = (now - row.last_order).days
        usual_gap = None
        if row.order_count > 1:
            usual_gap = (row.last_order - row.first_order).days / (row.order_count - 1)

        status = get_status(days, usual_gap)
        if status != "active":
            result.append({
                "customer_id": row.customer_id,
                "days_since_last_order": days,
                "status": status,
            })
    return result


def opt_out(db, customer_id):
    get_customer(db, customer_id).opted_out = True
