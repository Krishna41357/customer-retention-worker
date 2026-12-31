from core.database import SessionLocal
from guardrails.escalation import check_escalation
from services.activities import save_activity
from services.customers import get_customer
from services.messages import get_messages
from services.orders import get_orders


def ask_owner(customer_id, question, reason, quote=""):
    """Ask the owner to handle a genuine problem. Sends nothing to the customer."""
    with SessionLocal() as db:
        get_customer(db, customer_id)  # Stops here if the customer doesn't exist
        check_escalation(reason, quote, get_messages(db, customer_id), get_orders(db, customer_id))

        why = f'{question} Customer said: "{quote}"' if quote else question
        save_activity(db, customer_id, "ask_owner", reason, why, "needs_owner")
        db.commit()
