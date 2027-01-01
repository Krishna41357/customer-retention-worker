import json
from datetime import date
from typing import Literal

from pydantic import BaseModel

from guardrails.system import SCENARIOS, SYSTEM_PROMPT
from core.llm import ask_small_model, ask_strong_model
from schema.state_schema import AgentState
from tools.offer_discount import OFFERS

# The values each tool needs. customer_id is missing on purpose: act adds it, never the AI
TOOL_FIELDS = {
    "message_user": ["text", "approach", "scenario", "why"],
    "offer_discount": ["text", "offer_code", "scenario", "why"],
    "ask_owner": ["question", "reason", "quote"],
    "do_nothing": ["scenario", "why"],
    "opt_out_customer": ["reason", "why"],
}

TOOL_GUIDE = """
## Tools
- message_user: send a check-in, apology or question. Fill text and approach.
  approach is the main thing the message does: apology, reassurance, question, information or check_in.
- offer_discount: offer a discount, the owner approves it first. Fill text and offer_code.
- ask_owner: a genuine problem only the owner can solve. Fill question, reason and quote.
  reason is complaint, conflicting_info, owes_money or wants_owner. quote can be empty for owes_money.
- do_nothing: leave the customer alone for now.
- opt_out_customer: the customer clearly asked us to stop, or moved away. Fill reason.
  reason is asked_to_stop or moved_away.
Always fill scenario and why. Leave the other fields empty."""

APPROACHES = ["apology", "reassurance", "question", "information", "check_in"]


class Choice(BaseModel):
    action: Literal[tuple(TOOL_FIELDS)]  # type: ignore
    scenario: Literal[tuple(SCENARIOS)]  # type: ignore
    why: str
    text: str = ""
    approach: Literal[("", *APPROACHES)] = ""  # type: ignore
    offer_code: Literal[("", *OFFERS)] = ""  # type: ignore
    question: str = ""
    reason: str = ""
    quote: str = ""


def think(state: AgentState):
    """Ask the AI why the customer left and what to do. Runs nothing itself."""
    customer = {
        "today": date.today().isoformat(),
        "name": state["name"],
        "status": state.get("status"),
        "days_since_last_order": state.get("days_since_last_order"),
        "last_orders": state["orders"][:5],  # Newest first
        "chat": state["messages"][-10:],  # Oldest first
        "past_decisions": state["activities"],
        "what_worked": state.get("what_worked", []),  # All customers together
    }
    ask = ask_small_model
    if state["attempts"] > 0:
        # A guardrail refused the first choice, so show why and use the stronger model
        customer["refused_choice"] = {"action": state["action"], **state["tool_args"]}
        customer["refused_because"] = state["feedback"]
        ask = ask_strong_model

    instructions = SYSTEM_PROMPT + TOOL_GUIDE
    details = json.dumps(customer, ensure_ascii=False)
    try:
        choice = ask(instructions, details, Choice)
    except ValueError:  # The form was filled in wrongly
        choice = None
    if choice is None:
        choice = ask_strong_model(instructions, details, Choice)  # One more try
    if choice is None:
        raise RuntimeError("The model gave no answer")
    tool_args = {field: getattr(choice, field) for field in TOOL_FIELDS[choice.action]}
    return {"action": choice.action, "tool_args": tool_args}
