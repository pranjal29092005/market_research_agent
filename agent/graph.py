"""StateGraph wiring, conditional routing, and SQLite-backed checkpoints."""

from langgraph.graph import END, START, StateGraph

from agent.nodes import (analyze_market_node, approve_plan_node, broaden_search_node,
                         clarity_check_node, clarification_node, deduplicate_node,
                         fetch_jobs_node, intake_node, normalize_jobs_node,
                         search_plan_node)
from schemas.state import ScoutState


def route_after_clarity(state: dict) -> str:
    if state.get("status") == "needs_revised_request":
        return "end"
    return "clarify" if state.get("clarification_needed") else "plan"


def route_after_clarification(state: dict) -> str:
    return "end" if state.get("status") == "needs_revised_request" else "clarity"


def route_after_approval(state: dict) -> str:
    return "fetch" if state.get("plan_approved") else "end"


def route_after_volume(state: dict) -> str:
    volume = len(state.get("normalized_postings", []))
    if volume >= 20 or state.get("search_attempt", 0) >= 3:
        return "analysis"
    return "broaden"


def build_graph(checkpointer):
    graph = StateGraph(ScoutState)
    graph.add_node("intake", intake_node)
    graph.add_node("clarity_check", clarity_check_node)
    graph.add_node("clarification", clarification_node)
    graph.add_node("search_plan", search_plan_node)
    graph.add_node("approve_plan", approve_plan_node)
    graph.add_node("fetch_jobs", fetch_jobs_node)
    graph.add_node("normalize_jobs", normalize_jobs_node)
    graph.add_node("deduplicate", deduplicate_node)
    graph.add_node("broaden_search", broaden_search_node)
    graph.add_node("analyse_market", analyze_market_node)
    graph.add_edge(START, "intake")
    graph.add_edge("intake", "clarity_check")
    graph.add_conditional_edges("clarity_check", route_after_clarity, {"clarify": "clarification", "plan": "search_plan", "end": END})
    graph.add_conditional_edges("clarification", route_after_clarification, {"clarity": "clarity_check", "end": END})
    graph.add_edge("search_plan", "approve_plan")
    graph.add_conditional_edges("approve_plan", route_after_approval, {"fetch": "fetch_jobs", "end": END})
    graph.add_edge("fetch_jobs", "normalize_jobs")
    graph.add_edge("normalize_jobs", "deduplicate")
    graph.add_conditional_edges("deduplicate", route_after_volume, {"broaden": "broaden_search", "analysis": "analyse_market"})
    graph.add_edge("broaden_search", "fetch_jobs")
    graph.add_edge("analyse_market", END)
    return graph.compile(checkpointer=checkpointer)
