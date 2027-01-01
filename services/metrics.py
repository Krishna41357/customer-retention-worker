from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func

from schema.activities import Activity
from schema.messages import Message
from schema.metrics import DailyMetrics
from schema.orders import Order
from services.customers import get_all_statuses

RECOVERY_WINDOW = timedelta(days=30)
CHURN_PERIOD = timedelta(days=30)


def percent(part, total):
    return round(100 * part / total, 1) if total else None  # None: nobody to measure


def get_churn(db):
    """Follow the same customers from 30 days ago until now. New customers are counted apart."""
    start = datetime.now(timezone.utc) - CHURN_PERIOD
    before = {c["customer_id"]: c["status"] for c in get_all_statuses(db, as_of=start)}
    now = {c["customer_id"]: c["status"] for c in get_all_statuses(db)}

    # at_risk customers are still ours, only inactive ones are lost
    buying = [i for i, status in before.items() if status != "inactive"]
    lost = [i for i, status in before.items() if status == "inactive"]
    churned = sum(now[i] == "inactive" for i in buying)
    won_back = sum(now[i] != "inactive" for i in lost)
    return {
        "buying_at_start": len(buying),
        "churned": churned,
        "churn_percent": percent(churned, len(buying)),
        "retention_percent": percent(len(buying) - churned, len(buying)),
        "lost_at_start": len(lost),
        "won_back": won_back,
        "win_back_percent": percent(won_back, len(lost)),
        "new_customers": len(now) - len(before),
    }


def get_recovery(db):
    """Contacted customers who ordered within 30 days of our first message."""
    first_sent = dict(
        db.query(Message.customer_id, func.min(Message.created_at))
        .filter(Message.role == "assistant")
        .group_by(Message.customer_id)
        .all()
    )
    orders = [
        order
        for order in db.query(Order).filter(Order.customer_id.in_(first_sent)).all()
        if first_sent[order.customer_id]
        < order.ordered_at
        <= first_sent[order.customer_id] + RECOVERY_WINDOW
    ]
    recovered = {order.customer_id for order in orders}

    # Only customers whose 30 days are over count in the rate, whether they ordered or not.
    # Counting quick orders before then would make the rate look too high
    cutoff = datetime.now(timezone.utc) - RECOVERY_WINDOW
    finished = {i for i, sent_at in first_sent.items() if sent_at <= cutoff}
    return {
        "contacted": len(first_sent),
        "recovered_so_far": len(recovered),
        "recovered_revenue": str(sum(order.amount for order in orders)),
        "finished_30_days": len(finished),
        "finished_and_recovered": len(finished & recovered),
        "recovery_percent": percent(len(finished & recovered), len(finished)),
    }


def get_what_worked(db, at_least=1):
    """How often each action brought customers back, per situation. Discounts go by their code."""
    sent = {}
    for a in db.query(Activity).filter(Activity.status == "sent").all():
        # An approved draft was sent when the owner said yes, not when it was written
        sent_at = a.owner_decided_at or a.created_at
        tried = a.offer_code or a.approach
        sent.setdefault(a.customer_id, []).append((sent_at, a.scenario, tried))
    orders = {}
    for order in db.query(Order).filter(Order.customer_id.in_(sent)).all():
        orders.setdefault(order.customer_id, []).append(order.ordered_at)

    cutoff = datetime.now(timezone.utc) - RECOVERY_WINDOW
    counts = {}
    for customer_id, actions in sent.items():
        actions.sort(key=lambda action: action[0])
        for i, (sent_at, scenario, tried) in enumerate(actions):
            if sent_at > cutoff or not tried:
                continue  # Too early to judge, as in get_recovery
            # An order counts for the last thing we sent before it, not for everything earlier
            end = sent_at + RECOVERY_WINDOW
            if i + 1 < len(actions):
                end = min(end, actions[i + 1][0])
            count = counts.setdefault((scenario, tried), [0, 0])
            count[0] += 1
            count[1] += any(sent_at < ordered_at <= end for ordered_at in orders.get(customer_id, []))

    return [
        {"scenario": scenario, "tried": tried, "times": times, "came_back_percent": percent(back, times)}
        for (scenario, tried), (times, back) in sorted(counts.items())
        if times >= at_least
    ]


def save_metrics(db):
    """Save today's numbers. If today already has a row, it is kept as it is."""
    today = date.today()
    if db.get(DailyMetrics, today) is None:
        db.add(DailyMetrics(metric_date=today, **get_churn(db), **get_recovery(db)))
