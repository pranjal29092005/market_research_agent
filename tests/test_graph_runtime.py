from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

import agent.graph as graph_module
from schemas.models import SearchPlan


def test_clarification_interrupt_resumes_on_same_thread(monkeypatch):
    clarity_calls = 0

    def clarity(state):
        nonlocal clarity_calls
        clarity_calls += 1
        if clarity_calls == 1:
            return {"clarification_needed": True, "clarification_questions": ["Which engineering specialty?"], "clarification_round": 1}
        return {"clarification_needed": False, "role": "Software Engineer", "location": "Austin, Texas"}

    monkeypatch.setattr(graph_module, "clarity_check_node", clarity)
    monkeypatch.setattr(graph_module, "search_plan_node", lambda _: {"search_plan": SearchPlan(role="Software Engineer", location="Austin", title_variants=["Software Engineer"], pages=1, target_postings=1)})
    monkeypatch.setattr(graph_module, "approve_plan_node", lambda _: {"plan_approved": True})
    monkeypatch.setattr(graph_module, "fetch_jobs_node", lambda state: {"search_attempt": state.get("search_attempt", 0) + 1, "raw_postings": []})
    monkeypatch.setattr(graph_module, "normalize_jobs_node", lambda _: {"normalized_postings": []})
    monkeypatch.setattr(graph_module, "deduplicate_node", lambda state: {"normalized_postings": state.get("normalized_postings", [])})
    monkeypatch.setattr(graph_module, "analyze_market_node", lambda _: {"status": "completed"})

    graph = graph_module.build_graph(MemorySaver())
    config = {"configurable": {"thread_id": "stable-run-1"}}
    graph.invoke({"original_request": "Engineer jobs in Texas"}, config=config)
    paused = graph.get_state(config)
    assert paused.tasks[0].interrupts[0].value["kind"] == "clarification"

    graph.invoke(Command(resume={"specialty": "software", "city": "Austin"}), config=config)
    completed = graph.get_state(config)
    assert completed.values["clarification_answers"]["specialty"] == "software"
    assert completed.values["role"] == "Software Engineer"
    assert completed.values["status"] == "completed"
    assert completed.config["configurable"]["thread_id"] == "stable-run-1"


def test_clarification_stops_after_two_rounds(monkeypatch):
    def clarity(state):
        current = state.get("clarification_round", 0)
        if current >= 2:
            return {"status": "needs_revised_request", "clarification_needed": False}
        return {"clarification_needed": True, "clarification_questions": [f"Please clarify detail {current + 1}?"], "clarification_round": current + 1}

    monkeypatch.setattr(graph_module, "clarity_check_node", clarity)
    graph = graph_module.build_graph(MemorySaver())
    config = {"configurable": {"thread_id": "bounded-run"}}
    graph.invoke({"original_request": "Engineer jobs in Texas"}, config=config)
    graph.invoke(Command(resume={"answer": "first"}), config=config)
    graph.invoke(Command(resume={"answer": "second"}), config=config)
    state = graph.get_state(config)
    assert state.values["status"] == "needs_revised_request"
    assert not any(task.interrupts for task in state.tasks)
