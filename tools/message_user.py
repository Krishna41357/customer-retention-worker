from core.database import SessionLocal
from guardrails.output import check_output
from services.activities import save_activity
from services.messages import send_message


def message_user(customer_id, text, scenario, why):
    """Send a message to the customer and record why."""
    check_output(text, why)  # The owner doesn't see this message first, so it's checked fully
    with SessionLocal() as db:
        send_message(db, customer_id, text)
        save_activity(db, customer_id, "message_user", scenario, why, "sent", text)
        db.commit()  # Saves both together, or neither
