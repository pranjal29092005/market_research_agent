from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

import api
from schemas.state import ScoutState


def test_api_clarification_and_plan_approval_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "runs.sqlite3"))

    def intake(state):
        return {"clarification_round": 0, "clarification_answers": {}, "search_attempt": 0, "status": "processing"}

    def clarity(state):
        if not state.get("clarification_answers"):
            return {"clarification_needed": True, "clarification_questions": ["Which specialty?"], "clarification_round": 1}
        return {"clarification_needed": False, "role": "Software Engineer", "location": "Austin"}

    def clarify(state):
        value = interrupt({"kind": "clarification", "questions": state["clarification_questions"]})
        return {"clarification_answers": value}

    def plan(state):
        return {"search_plan": {"role": "Software Engineer", "location": "Austin"}}

    def approval(state):
        decision = interrupt({"kind": "plan_approval", "plan": state["search_plan"]})
        return {"plan_approved": decision.get("approved", False)}

    def finish(state):
        return {"status": "completed", "normalized_postings": [], "raw_postings": [], "markdown_report": "# Complete"}

    graph = StateGraph(ScoutState)
    graph.add_node("intake", intake)
    graph.add_node("clarity_check", clarity)
    graph.add_node("clarification", clarify)
    graph.add_node("search_plan", plan)
    graph.add_node("approve_plan", approval)
    graph.add_node("fetch_jobs", finish)
    graph.add_edge(START, "intake")
    graph.add_edge("intake", "clarity_check")
    graph.add_conditional_edges("clarity_check", lambda s: "clarify" if s["clarification_needed"] else "plan", {"clarify": "clarification", "plan": "search_plan"})
    graph.add_edge("clarification", "clarity_check")
    graph.add_edge("search_plan", "approve_plan")
    graph.add_conditional_edges("approve_plan", lambda s: "fetch" if s.get("plan_approved") else "end", {"fetch": "fetch_jobs", "end": END})
    graph.add_edge("fetch_jobs", END)
    compiled = graph.compile(checkpointer=MemorySaver())
    monkeypatch.setattr(api, "get_graph", lambda: compiled)

    with TestClient(api.app) as client:
        started = client.post("/api/runs", json={"request": "Engineer jobs in Texas"})
        assert started.status_code == 200
        run = started.json()
        assert run["status"] == "clarification"
        clarified = client.post(f"/api/runs/{run['run_id']}/clarification", json={"answers": {"specialty": "Software Engineer"}})
        assert clarified.status_code == 200
        assert clarified.json()["status"] == "plan_approval"
        completed = client.post(f"/api/runs/{run['run_id']}/plan", json={"approved": True})
        assert completed.status_code == 200
        assert completed.json()["status"] == "completed"
        assert client.get(f"/api/runs/{run['run_id']}").status_code == 200
        assert client.get("/api/runs").json()[0]["run_id"] == run["run_id"]
        deleted = client.delete(f"/api/runs/{run['run_id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/runs/{run['run_id']}").status_code == 404
        assert client.get("/api/runs").json() == []
