from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_

from schema.activities import Activity
from schema.messages import Message
from services.messages import send_message


def has_recent_activity(db, customer_id, days=7):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    activity = (
        db.query(Activity)
        .filter(
            Activity.customer_id == customer_id,
            Activity.status != "failed",  # Nothing reached the customer, so try again
            # A draft still waiting for the owner counts, however old it is
            or_(Activity.created_at > cutoff, Activity.status == "waiting_for_approval"),
        )
        .first()
    )
    # A draft can be sent days after it was written, so check the sent message too
    message = (
        db.query(Message)
        .filter(
            Message.customer_id == customer_id,
            Message.role == "assistant",
            Message.created_at > cutoff,
        )
        .first()
    )
    return activity is not None or message is not None


def has_new_reply(db, customer_id):
    # True when the customer wrote after the agent's last decision
    last_reply = (
        db.query(func.max(Message.created_at))
        .filter(Message.customer_id == customer_id, Message.role == "user")
        .scalar()
    )
    last_activity = (
        db.query(func.max(Activity.created_at))
        .filter(Activity.customer_id == customer_id, Activity.status != "failed")
        .scalar()
    )
    if last_reply is None:
        return False
    return last_activity is None or last_reply > last_activity


def save_activity(
    db, customer_id, action, scenario, why, status, draft=None, offer_code=None, approach=None
):
    db.add(Activity(
        customer_id=customer_id,
        action=action,
        scenario=scenario,
        why=why,
        status=status,
        draft=draft,
        offer_code=offer_code,
        approach=approach,
    ))


def get_last_activity_id(db, customer_id):
    last_id = (
        db.query(func.max(Activity.activity_id))
        .filter(Activity.customer_id == customer_id)
        .scalar()
    )
    return last_id or 0


def get_activities(db, customer_id, limit=5):
    # The agent's latest decisions, oldest first like the chat
    rows = (
        db.query(Activity)
        .filter(Activity.customer_id == customer_id)
        .order_by(Activity.activity_id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "date": row.created_at.date().isoformat(),
            "action": row.action,
            "scenario": row.scenario,
            "why": row.why,
            "draft": row.draft,
            "status": row.status,
        }
        for row in reversed(rows)
    ]


def get_waiting(db):
    return (
        db.query(Activity)
        .filter(Activity.status == "waiting_for_approval")
        .order_by(Activity.activity_id)
        .all()
    )


def get_one_waiting(db, activity_id):
    # Locks the row, so two clicks at once can't both go through
    activity = db.get(Activity, activity_id, with_for_update=True, populate_existing=True)
    if activity is None or activity.status != "waiting_for_approval":
        raise ValueError("Activity is not waiting for approval")
    return activity


def approve(db, activity_id):
    activity = get_one_waiting(db, activity_id)
    if not activity.draft:
        raise ValueError("Activity has no draft to send")
    send_message(db, activity.customer_id, activity.draft)
    activity.status = "sent"
    activity.owner_decided_at = func.now()


def reject(db, activity_id):
    activity = get_one_waiting(db, activity_id)
    activity.status = "rejected"
    activity.owner_decided_at = func.now()


def get_open_cases(db, customer_id=None):
    """Activities the owner still has to handle, oldest first."""
    query = db.query(Activity).filter(Activity.status == "needs_owner")
    if customer_id is not None:
        query = query.filter(Activity.customer_id == customer_id)
    return query.order_by(Activity.activity_id).all()


def close_case(db, case_id, note):
    """Close this case and the customer's older ones. Newer messages stay open."""
    case = db.get(Activity, case_id)
    if case is None or case.status != "needs_owner":
        raise ValueError("Case is not open")
    for activity in get_open_cases(db, case.customer_id):
        if activity.activity_id <= case_id:
            activity.status = "resolved"
            activity.owner_decided_at = func.now()
    if note:
        case.why += f" Owner's answer: {note}"  # The AI sees this in past_decisions
