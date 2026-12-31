from langgraph.graph import END, START, StateGraph

from core.checkpointer import checkpointer
from nodes.act import act
from nodes.route import route
from nodes.think import think
from schema.state_schema import AgentState


def after_route(state: AgentState):
    return END if state["skip_reason"] else "think"


def after_act(state: AgentState):
    return "think" if state["result"] == "try_again" else END


builder = StateGraph(AgentState)
builder.add_node("route", route)
builder.add_node("think", think)
builder.add_node("act", act)

builder.add_edge(START, "route")
builder.add_conditional_edges("route", after_route, ["think", END])
builder.add_edge("think", "act")
builder.add_conditional_edges("act", after_act, ["think", END])

graph = builder.compile(checkpointer=checkpointer)
