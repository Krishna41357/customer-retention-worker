from core.database import SessionLocal
from guardrails.message_text import check_text
from guardrails.output import check_output
from services.activities import save_activity
from services.messages import send_message


def message_user(customer_id, text, approach, scenario, why, ready_made=False):
    """Send a message to the customer and record why."""
    if ready_made:
        check_text(text)  # Written by us, so it needs no AI check. The AI can't set ready_made
    else:
        check_output(text, why)  # The owner doesn't see this message first, so it's checked fully
    with SessionLocal() as db:
        send_message(db, customer_id, text)
        save_activity(db, customer_id, "message_user", scenario, why, "sent", text, approach=approach)
        db.commit()  # Saves both together, or neither
