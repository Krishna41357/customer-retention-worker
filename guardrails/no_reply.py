from services.activities import save_activity
from services.customers import opt_out
from services.messages import count_unanswered

MAX_UNANSWERED = 3


def stop_if_no_reply(db, customer_id):
    """After 3 unanswered messages, tell the owner and stop messaging the customer."""
    count = count_unanswered(db, customer_id)
    if count < MAX_UNANSWERED:
        return False

    opt_out(db, customer_id)
    why = f"No reply or order after {count} messages, so we stopped messaging them"
    save_activity(db, customer_id, "opt_out_customer", "no_reply", why, "needs_owner")
    db.commit()
    return True
