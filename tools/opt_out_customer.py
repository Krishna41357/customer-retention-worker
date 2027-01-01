from core.database import SessionLocal
from guardrails.opt_out import check_opt_out
from services.activities import get_one_waiting, get_waiting, save_activity
from services.customers import opt_out
from services.messages import get_messages


def opt_out_customer(customer_id, reason, why):
    """Stop all future messages to this customer."""
    with SessionLocal() as db:
        check_opt_out(reason, get_messages(db, customer_id))
        opt_out(db, customer_id)

        # Drafts still waiting can no longer be sent. Not "rejected": the owner didn't say no
        for activity in get_waiting(db):
            if activity.customer_id == customer_id:
                get_one_waiting(db, activity.activity_id).status = "cancelled"

        save_activity(db, customer_id, "opt_out_customer", reason, why, "opted_out")
        db.commit()
