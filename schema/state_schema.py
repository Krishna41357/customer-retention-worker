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
    # Why route stopped the run, empty when it should go on
    skip_reason: str
    # Chosen by think: a tool name and the values it needs
    action: str
    tool_args: dict
    # Filled when a guardrail refuses, so think can try again
    feedback: str
    attempts: int
