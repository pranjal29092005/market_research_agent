"""Command-line interface; usable without the optional React client."""

from __future__ import annotations

import sqlite3
import uuid

import typer
from dotenv import load_dotenv
from langgraph.types import Command

import database
from agent.graph import build_graph
from schemas.models import HiringRequest

app = typer.Typer(help="Research an evidence-backed talent market from live job postings.")


def _graph():
    from langgraph.checkpoint.sqlite import SqliteSaver
    connection = sqlite3.connect(database.database_path(), check_same_thread=False)
    checkpointer = SqliteSaver(connection)
    checkpointer.setup()
    return build_graph(checkpointer), connection


@app.command()
def scout(request: str = typer.Argument(None, help="Hiring request, e.g. 'Data Analyst jobs in Bangalore, India'")):
    """Run the agent interactively and save its report under output/."""
    load_dotenv()
    database.initialize_database()
    request_text = request or typer.prompt("Describe the role and location")
    payload = HiringRequest(request=request_text)
    run_id = str(uuid.uuid4())
    graph, connection = _graph()
    config = {"configurable": {"thread_id": run_id}}
    result = graph.invoke({"original_request": payload.request}, config=config)
    while True:
        snapshot = graph.get_state(config)
        interrupts = [intr for task in snapshot.tasks for intr in task.interrupts]
        if not interrupts:
            break
        interrupt_data = interrupts[0].value
        kind = interrupt_data.get("kind")
        if kind == "clarification":
            typer.echo("\nClarification needed:")
            answers = {}
            for question in interrupt_data.get("questions", []):
                typer.echo(f"- {question}")
                answers[question] = typer.prompt("Your answer")
            result = graph.invoke(Command(resume=answers), config=config)
        elif kind == "plan_approval":
            plan = interrupt_data.get("plan", {})
            typer.echo("\nProposed search plan:")
            typer.echo(f"Role: {plan.get('role')} | Location: {plan.get('location')}")
            typer.echo(f"Title variants: {', '.join(plan.get('title_variants', []))} | Pages: {plan.get('pages')}")
            if not typer.confirm("Approve this search plan?", default=True):
                graph.invoke(Command(resume={"approved": False}), config=config)
                break
            result = graph.invoke(Command(resume={"approved": True}), config=config)
    values = graph.get_state(config).values
    brief = values.get("market_brief")
    if brief:
        output_dir = __import__("pathlib").Path("output")
        output_dir.mkdir(exist_ok=True)
        (output_dir / f"{run_id}.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
        (output_dir / f"{run_id}.md").write_text(values["markdown_report"], encoding="utf-8")
        typer.echo(values["markdown_report"])
        typer.echo(f"\nSaved report files under output/ (run {run_id}).")
    else:
        typer.echo("Run ended without a market brief. See the run state above or make the request more specific.")
    connection.close()


if __name__ == "__main__":
    app()
