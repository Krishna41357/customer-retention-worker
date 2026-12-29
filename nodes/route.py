from database import SessionLocal
from schema.state_schema import AgentState
from services.activities import get_activities, has_new_reply, has_recent_activity
from services.customers import get_customer
from services.messages import get_messages
from services.orders import get_orders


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

        return {
            "name": customer.name,
            "orders": get_orders(db, customer_id),
            "messages": get_messages(db, customer_id),
            "activities": get_activities(db, customer_id),
            "skip_reason": skip_reason,
            "feedback": "",
            "attempts": 0,
        }
