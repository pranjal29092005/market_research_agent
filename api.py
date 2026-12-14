"""FastAPI endpoints for starting, resuming, and viewing scout runs."""

from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command

import database
from agent.graph import build_graph
from schemas.models import ClarificationAnswer, HiringRequest, PlanApproval

load_dotenv()

_graph = None
_checkpoint_connection = None


def get_graph():
    global _graph, _checkpoint_connection
    if _graph is None:
        try:
            from langgraph.checkpoint.sqlite import SqliteSaver
        except ImportError as exc:
            raise RuntimeError("Install the project dependencies with `pip install -r requirements.txt` to enable persistent agent runs.") from exc
        _checkpoint_connection = sqlite3.connect(database.database_path(), check_same_thread=False)
        checkpointer = SqliteSaver(_checkpoint_connection)
        checkpointer.setup()
        _graph = build_graph(checkpointer)
    return _graph


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.initialize_database()
    yield
    if _checkpoint_connection is not None:
        _checkpoint_connection.close()


app = FastAPI(title="Talent Market Scout API", version="1.0.0", lifespan=lifespan)
origins = [item.strip() for item in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if item.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])


def _snapshot(run_id: str) -> dict:
    try:
        snapshot = get_graph().get_state({"configurable": {"thread_id": run_id}})
        values = snapshot.values or {}
        pending = list(snapshot.tasks or [])
        interrupt_payload = None
        for task in pending:
            for item in getattr(task, "interrupts", ()):
                interrupt_payload = getattr(item, "value", None)
        brief = values.get("market_brief")
        return {"state": values, "interrupt": interrupt_payload, "brief": brief.model_dump(mode="json") if brief else None, "markdown_report": values.get("markdown_report")}
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Run checkpoint not found: {exc}") from exc


def _status(snapshot: dict) -> str:
    if snapshot["interrupt"]:
        return snapshot["interrupt"].get("kind", "waiting")
    return snapshot["state"].get("status", "processing")


def _persist(run_id: str, request_text: str, snapshot: dict) -> dict:
    status = _status(snapshot)
    state = snapshot["state"]
    database.save_run(run_id, request_text, status, state, snapshot["brief"], snapshot["markdown_report"])
    return {"run_id": run_id, "status": status, "interrupt": snapshot["interrupt"], "brief": snapshot["brief"], "markdown_report": snapshot["markdown_report"]}


@app.get("/health")
def health():
    return {"status": "ok", "service": "talent-market-scout"}


@app.get("/api/runs")
def runs():
    return database.list_runs()


@app.post("/api/runs")
def start_run(payload: HiringRequest):
    run_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": run_id}}
    initial = payload.model_dump(exclude_none=True)
    initial["original_request"] = payload.request
    try:
        get_graph().invoke(initial, config=config)
        return _persist(run_id, payload.request, _snapshot(run_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        database.save_run(run_id, payload.request, "failed", {"errors": [str(exc)]})
        raise HTTPException(status_code=502, detail=f"Run failed: {exc}") from exc


@app.delete("/api/runs/{run_id}", status_code=204)
def delete_run(run_id: str):
    if not database.get_run(run_id):
        raise HTTPException(status_code=404, detail="Run not found.")
    try:
        checkpointer = getattr(get_graph(), "checkpointer", None)
        delete_thread = getattr(checkpointer, "delete_thread", None)
        if callable(delete_thread):
            delete_thread(run_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not delete run checkpoint: {exc}") from exc
    database.delete_run(run_id)
    return Response(status_code=204)


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    stored = database.get_run(run_id)
    if not stored:
        raise HTTPException(status_code=404, detail="Run not found.")
    snapshot = _snapshot(run_id)
    return {"run_id": run_id, "status": _status(snapshot), "interrupt": snapshot["interrupt"], "state": snapshot["state"], "brief": snapshot["brief"], "markdown_report": snapshot["markdown_report"]}


@app.post("/api/runs/{run_id}/clarification")
def answer_clarification(run_id: str, payload: ClarificationAnswer):
    stored = database.get_run(run_id)
    if not stored:
        raise HTTPException(status_code=404, detail="Run not found.")
    try:
        get_graph().invoke(Command(resume=payload.answers), config={"configurable": {"thread_id": run_id}})
        return _persist(run_id, stored["original_request"], _snapshot(run_id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not resume clarification: {exc}") from exc


@app.post("/api/runs/{run_id}/plan")
def approve_plan(run_id: str, payload: PlanApproval):
    stored = database.get_run(run_id)
    if not stored:
        raise HTTPException(status_code=404, detail="Run not found.")
    try:
        get_graph().invoke(Command(resume={"approved": payload.approved, "edits": payload.edits}), config={"configurable": {"thread_id": run_id}})
        return _persist(run_id, stored["original_request"], _snapshot(run_id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not process plan decision: {exc}") from exc
