import logging
from datetime import date, datetime
from threading import Lock

from core.database import SessionLocal
from guardrails.escalation import get_words
from guardrails.opt_in import opt_in_returning
from guardrails.opt_out import asked_to_stop
from schema.activities import Activity
from services.activities import (
    get_open_cases,
    has_new_reply,
    has_recent_activity,
    save_activity,
)
from services.customers import get_all_statuses, get_customer, get_customers_to_contact
from services.messages import get_messages, save_reply
from workflow.first_message import is_first_contact, send_acknowledgement, send_first_message
from workflow.graph import graph

MAX_CUSTOMERS = 20  # Per audit, so the cost of one run has a limit
AT_ONCE = 3

audit_lock = Lock()  # Only one audit at a time, a second one is turned away
work_lock = Lock()  # An audit and a reply wait for each other, so nobody is answered twice


def pick_customers(db):
    """Lost customers we may contact now, at most MAX_CUSTOMERS."""
    picked = []
    for customer in get_customers_to_contact(db):
        customer_id = customer["customer_id"]
        if get_open_cases(db, customer_id):
            continue  # The owner is handling this customer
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


def report_error(customer_id, error):
    logging.error("Audit failed for customer %s", customer_id, exc_info=error)
    return {"customer_id": customer_id, "result": "error", "detail": type(error).__name__}


def send_first_messages(customers):
    results = []
    for customer in customers:
        customer_id = customer["customer_id"]
        try:
            send_first_message(customer_id)
            results.append({"customer_id": customer_id, "result": "done", "detail": "first_message"})
        except Exception as error:  # One customer's error doesn't stop the others
            results.append(report_error(customer_id, error))
    return results


def summarise(customer_id, state):
    if isinstance(state, Exception):
        return report_error(customer_id, state)
    if state["skip_reason"]:
        return {"customer_id": customer_id, "result": "skipped", "detail": state["skip_reason"]}
    return {"customer_id": customer_id, "result": state["result"], "detail": state["action"]}


def run_audit():
    """Find lost customers and contact them. Rules decide who, so there is no AI here."""
    if not audit_lock.acquire(blocking=False):
        return {"status": "already_running", "customers": []}
    try:
        with work_lock:
            return {"status": "finished", "customers": contact_customers()}
    finally:
        audit_lock.release()


def contact_customers():
    """Send new contacts a ready-made message and run the graph for the rest."""
    with SessionLocal() as db:
        opt_in_returning(db)
        picked = pick_customers(db)
        first = [c for c in picked if is_first_contact(db, c["customer_id"])]
        customers = [c for c in picked if c not in first]

        configs = [
            {
                # One thread per customer per day, so a crashed run can be found again
                "configurable": {"thread_id": f"audit-{date.today()}-{c['customer_id']}"},
                "max_concurrency": AT_ONCE,
                "run_name": f"customer-{c['customer_id']}",  # The name shown in LangSmith
            }
            for c in customers
        ]
        inputs = [get_input(db, c, config) for c, config in zip(customers, configs)]

    results = send_first_messages(first)
    # return_exceptions: one customer's error doesn't stop the others
    states = graph.batch(inputs, configs, return_exceptions=True)
    results += [summarise(c["customer_id"], s) for c, s in zip(customers, states)]
    return results


def needs_acknowledgement(db, customer_id):
    """True if the owner has this customer's case and the customer wasn't told yet."""
    cases = get_open_cases(db, customer_id)
    if not cases or get_customer(db, customer_id).opted_out:
        return False
    if any(case.action == "opt_out_customer" for case in cases):
        return False  # They may have asked us to stop, so stay silent
    return (
        db.query(Activity)
        .filter(
            Activity.customer_id == customer_id,
            Activity.scenario == "owner_case",
            Activity.activity_id > cases[0].activity_id,
        )
        .first()
        is None
    )


def handle_reply(customer_id, text):
    """Save a customer's reply, then let the agent answer it or pass it to the owner."""
    # Saved after the wait, so the reply is always newer than anything an audit just sent
    with work_lock:
        with SessionLocal() as db:
            save_reply(db, customer_id, text)  # ValueError if the customer doesn't exist
            reason = None
            if get_customer(db, customer_id).opted_out:
                reason = "opted_out_reply"
            # "Stop" still goes to the agent, so an open case can't delay an opt-out
            elif get_open_cases(db, customer_id) and not asked_to_stop(" ".join(get_words(text))):
                reason = "new_message"
            if reason:
                save_activity(
                    db, customer_id, "ask_owner", reason, f'Customer wrote: "{text}"', "needs_owner"
                )
            db.commit()

        if reason:
            result = {"customer_id": customer_id, "result": "owner", "detail": reason}
        else:
            result = answer_with_agent(customer_id)

        with SessionLocal() as db:
            acknowledge = needs_acknowledgement(db, customer_id)
        if acknowledge:
            send_acknowledgement(customer_id)
        return result


def answer_with_agent(customer_id):
    """Run the graph once for this customer."""
    with SessionLocal() as db:
        statuses = {c["customer_id"]: c for c in get_all_statuses(db)}
    customer = statuses.get(customer_id, {})  # Empty if they never ordered
    config = {
        "configurable": {"thread_id": f"reply-{customer_id}-{datetime.now().isoformat()}"},
        "run_name": f"reply-customer-{customer_id}",
    }
    try:
        state = graph.invoke({
            "customer_id": customer_id,
            "status": customer.get("status"),
            "days_since_last_order": customer.get("days_since_last_order"),
        }, config)
    except Exception as error:
        return report_error(customer_id, error)
    return summarise(customer_id, state)
