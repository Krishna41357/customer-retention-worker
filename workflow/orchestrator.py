import logging
from datetime import date
from threading import Lock

from core.database import SessionLocal
from guardrails.opt_in import opt_in_returning
from services.activities import has_new_reply, has_recent_activity
from services.customers import get_customers_to_contact
from services.messages import get_messages
from workflow.graph import graph

MAX_CUSTOMERS = 20  # Per audit, so the cost of one run has a limit
AT_ONCE = 3

audit_lock = Lock()


def pick_customers(db):
    """Lost customers we may contact now, at most MAX_CUSTOMERS."""
    picked = []
    for customer in get_customers_to_contact(db):
        customer_id = customer["customer_id"]
        # Same rule as route, used here so skipped customers don't take up places
        if has_new_reply(db, customer_id) or not has_recent_activity(db, customer_id):
            picked.append(customer)
        if len(picked) == MAX_CUSTOMERS:
            break
    return picked


def get_input(db, customer, config):
    """None continues today's unfinished run. The customer's details start a new one."""
    saved = graph.get_state(config)
    if saved.next:
        old_chat = saved.values.get("messages")
        # If the chat changed after the crash, the saved state is out of date
        if old_chat is None or old_chat == get_messages(db, customer["customer_id"]):
            return None
    return customer


def summarise(customer_id, state):
    if isinstance(state, Exception):
        logging.error("Audit failed for customer %s", customer_id, exc_info=state)
        return {"customer_id": customer_id, "result": "error", "detail": type(state).__name__}
    if state["skip_reason"]:
        return {"customer_id": customer_id, "result": "skipped", "detail": state["skip_reason"]}
    return {"customer_id": customer_id, "result": state["result"], "detail": state["action"]}


def run_audit():
    """Find lost customers and run the graph once for each. Rules only, no AI here."""
    if not audit_lock.acquire(blocking=False):
        return {"status": "already_running", "customers": []}
    try:
        with SessionLocal() as db:
            opt_in_returning(db)
            customers = pick_customers(db)
            configs = [
                {
                    # One thread per customer per day, so a crashed run can be found again
                    "configurable": {"thread_id": f"audit-{date.today()}-{c['customer_id']}"},
                    "max_concurrency": AT_ONCE,
                }
                for c in customers
            ]
            inputs = [get_input(db, c, config) for c, config in zip(customers, configs)]

        # return_exceptions: one customer's error doesn't stop the others
        states = graph.batch(inputs, configs, return_exceptions=True)
        results = [summarise(c["customer_id"], s) for c, s in zip(customers, states)]
        return {"status": "finished", "customers": results}
    finally:
        audit_lock.release()
