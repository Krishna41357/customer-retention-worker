from sqlalchemy import func

from guardrails.escalation import get_words
from guardrails.opt_out import asked_to_stop
from schema.activities import Activity
from schema.customers import Customer
from schema.orders import Order
from services.activities import save_activity
from services.messages import get_messages


def opt_in_returning(db):
    """Turn messages back on for customers who ordered after they were opted out."""
    for customer in db.query(Customer).filter(Customer.opted_out.is_(True)).all():
        customer_id = customer.customer_id
        opt_out = (
            db.query(Activity)
            .filter(Activity.customer_id == customer_id, Activity.action == "opt_out_customer")
            .order_by(Activity.activity_id.desc())
            .first()
        )
        # Without a known reason, or if they asked us to stop, they stay opted out
        if opt_out is None or opt_out.scenario not in ("moved_away", "no_reply"):
            continue
        replies = [m["content"] for m in get_messages(db, customer_id) if m["role"] == "user"]
        if any(asked_to_stop(" ".join(get_words(reply))) for reply in replies):
            continue

        last_order = (
            db.query(func.max(Order.ordered_at))
            .filter(Order.customer_id == customer_id)
            .scalar()
        )
        if last_order is not None and last_order > opt_out.created_at:
            customer.opted_out = False
            why = f"Ordered again after being opted out ({opt_out.scenario})"
            save_activity(db, customer_id, "opt_in_customer", "re_ordered", why, "opted_in")
    db.commit()
