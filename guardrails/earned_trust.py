from schema.activities import Activity

APPROVALS_NEEDED = 10
CHECK_EVERY = 5  # Even when trusted, every 5th offer goes to the owner


def can_send_alone(db, offer_code):
    """True if the owner approved this offer 10 times in a row and no spot check is due.

    Each offer earns its own trust: approvals of 5% say nothing about 10%.
    """
    offers = db.query(Activity).filter(Activity.offer_code == offer_code)
    decisions = (
        offers.filter(Activity.owner_decided_at.is_not(None))
        .order_by(Activity.owner_decided_at.desc())
        .limit(APPROVALS_NEEDED)
        .all()
    )
    if len(decisions) < APPROVALS_NEEDED or any(d.status != "sent" for d in decisions):
        return False  # One rejection means 10 new approvals are needed

    sent_alone = offers.filter(
        Activity.status == "sent",
        Activity.owner_decided_at.is_(None),
        Activity.created_at > decisions[0].owner_decided_at,
    ).count()
    return sent_alone < CHECK_EVERY - 1
