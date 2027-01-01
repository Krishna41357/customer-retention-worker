from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.database import get_db
from schema.metrics import DailyMetrics
from services.activities import approve, get_waiting, reject
from services.customers import get_customer
from services.metrics import get_churn, get_recovery
from workflow.orchestrator import handle_reply, run_audit

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/run")
def run():
    """Start an audit now and wait for its summary."""
    return run_audit()


@router.get("/results")
def results(db=Depends(get_db)):
    """Today's live numbers, and one saved row per day, newest first."""
    history = db.query(DailyMetrics).order_by(DailyMetrics.metric_date.desc()).limit(30).all()
    return {"churn": get_churn(db), "recovery": get_recovery(db), "history": history}


class Decision(BaseModel):
    approved: bool


@router.get("/approvals")
def approvals(db=Depends(get_db)):
    """Discount messages waiting for the owner."""
    return [
        {
            "activity_id": activity.activity_id,
            "customer": get_customer(db, activity.customer_id).name,
            "why": activity.why,
            "draft": activity.draft,
        }
        for activity in get_waiting(db)
    ]


@router.post("/approvals/{activity_id}")
def decide(activity_id: int, decision: Decision, db=Depends(get_db)):
    """The owner's answer. Approving sends the draft, rejecting sends nothing."""
    try:
        if decision.approved:
            approve(db, activity_id)
        else:
            reject(db, activity_id)
    except ValueError as error:  # Already decided, or the customer has opted out
        raise HTTPException(409, str(error))
    db.commit()
    return {"activity_id": activity_id, "status": "sent" if decision.approved else "rejected"}


class Reply(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@router.post("/customers/{customer_id}/reply")
def reply(customer_id: int, body: Reply):
    """A message from the customer. The agent answers it straight away."""
    try:
        return handle_reply(customer_id, body.text)
    except ValueError as error:
        raise HTTPException(404, str(error))
