from core.database import SessionLocal
from guardrails.output import CheckFailed
from schema.state_schema import AgentState
from services.activities import get_last_activity_id, save_activity
from tools.ask_owner import ask_owner
from tools.do_nothing import do_nothing
from tools.message_user import message_user
from tools.offer_discount import offer_discount
from tools.opt_out_customer import opt_out_customer

TOOLS = {
    "message_user": message_user,
    "offer_discount": offer_discount,
    "ask_owner": ask_owner,
    "do_nothing": do_nothing,
    "opt_out_customer": opt_out_customer,
}
MAX_ATTEMPTS = 2


def save_problem(state, scenario, error, status):
    wanted = state["tool_args"].get("why") or state["tool_args"].get("question")
    why = f"{error}. The AI wanted to do this because: {wanted}"
    with SessionLocal() as db:
        save_activity(db, state["customer_id"], state["action"], scenario, why, status)
        db.commit()


def act(state: AgentState):
    """Run the tool that think picked. The guardrails inside it can refuse."""
    attempts = state["attempts"] + 1

    # After a crash, act can run again. A newer activity means the work is already done
    with SessionLocal() as db:
        if get_last_activity_id(db, state["customer_id"]) > state["last_activity_id"]:
            return {"result": "done", "feedback": "", "attempts": attempts}

    try:
        TOOLS[state["action"]](state["customer_id"], **state["tool_args"])
        return {"result": "done", "feedback": "", "attempts": attempts}

    except CheckFailed as error:
        save_problem(state, "check_failed", error, "failed")  # The next audit tries again
        return {"result": "failed", "feedback": str(error), "attempts": attempts}

    except ValueError as error:
        # A refused opt-out gets no second try: the customer may have said stop
        # in words our check doesn't know, so we must not message them
        if attempts < MAX_ATTEMPTS and state["action"] != "opt_out_customer":
            return {"result": "try_again", "feedback": str(error), "attempts": attempts}

        save_problem(state, "unverified", error, "needs_owner")
        return {"result": "owner", "feedback": str(error), "attempts": attempts}
