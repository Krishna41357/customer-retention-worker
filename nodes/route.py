from core.database import SessionLocal
from guardrails.no_reply import stop_if_no_reply
from schema.state_schema import AgentState
from services.activities import (
    get_activities,
    get_last_activity_id,
    has_new_reply,
    has_recent_activity,
)
from services.customers import get_customer
from services.messages import get_messages
from services.metrics import get_what_worked
from services.orders import get_orders

ENOUGH_CASES = 10  # Fewer than this could be luck, so the AI doesn't see it


def route(state: AgentState):
    """Load the customer and decide whether to go on. Uses no AI."""
    customer_id = state["customer_id"]
    with SessionLocal() as db:
        customer = get_customer(db, customer_id)

        skip_reason = ""
        if customer.opted_out:
            skip_reason = "Customer has opted out"
        # A new reply is answered straight away, without the 7-day wait
        elif not has_new_reply(db, customer_id) and has_recent_activity(db, customer_id):
            skip_reason = "Contacted in the last 7 days"
        # Comes after the 7-day check, so the last message also gets 7 days
        elif stop_if_no_reply(db, customer_id):
            skip_reason = "No reply after 3 messages"

        return {
            "name": customer.name,
            "orders": get_orders(db, customer_id),
            "messages": get_messages(db, customer_id),
            "activities": get_activities(db, customer_id),
            "what_worked": get_what_worked(db, ENOUGH_CASES),
            "last_activity_id": get_last_activity_id(db, customer_id),
            "skip_reason": skip_reason,
            "feedback": "",
            "attempts": 0,
        }
