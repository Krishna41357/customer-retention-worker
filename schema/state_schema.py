from typing import TypedDict


class AgentState(TypedDict):
    # Loaded by route
    customer_id: int
    name: str
    # at_risk or inactive
    status: str
    days_since_last_order: int
    orders: list[dict]
    # Full chat, oldest first: {"role": "user" or "assistant", "content": "..."}
    messages: list[dict]
    # The agent's past decisions, oldest first
    activities: list[dict]
    # What brought customers back before, across all customers
    what_worked: list[dict]
    # Newest activity when the run started, so act can tell if it already ran
    last_activity_id: int
    # Why route stopped the run, empty when it should go on
    skip_reason: str
    # Chosen by think: a tool name and the values it needs
    action: str
    tool_args: dict
    # Set by act: done, try_again, owner or failed
    result: str
    # Filled when a guardrail refuses, so think can try again
    feedback: str
    attempts: int
