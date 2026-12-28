from typing import TypedDict


class AgentState(TypedDict):
    customer_id: int
    days_since_last_order: int
    scenario: str
    action: str
    why: str
    message: str
    needs_approval: bool
