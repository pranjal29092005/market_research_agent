"""Generate genuine assessment samples from the configured live APIs.

Run only after setting Groq and Adzuna credentials in the ignored local .env.
This script never emits mock job records or placeholder reports.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from langgraph.types import Command

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import database
from agent.graph import build_graph


def answer_for(question: str) -> str:
    text = question.casefold()
    if any(word in text for word in ("special", "discipline", "type of engineer", "engineering field")):
        return "Software Engineer"
    if any(word in text for word in ("senior", "level", "experience", "years")):
        return "Mid-level, 3–5 years of experience"
    if any(word in text for word in ("where", "city", "geographic", "location", "scope")):
        return "Austin, Texas"
    return "Software Engineer; Austin, Texas; Mid-level, 3–5 years of experience"


def run_one(name: str) -> None:
    sample_dir = ROOT / "samples" / name
    input_data = json.loads((sample_dir / "input.json").read_text(encoding="utf-8"))
    request = input_data["request"]
    run_id = str(uuid4())
    db_path = database.database_path()
    conn = sqlite3.connect(db_path, check_same_thread=False)
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver
        saver = SqliteSaver(conn)
        saver.setup()
        graph = build_graph(saver)
        config = {"configurable": {"thread_id": run_id}}
        print(f"Starting live {name.replace('_', ' ')} run (thread {run_id[:8]}).")
        graph.invoke({"original_request": request}, config=config)
        clarification_questions: list[str] = []
        human_answers: dict[str, str] = {}
        approved_plan: dict | None = None
        while True:
            snapshot = graph.get_state(config)
            interrupts = [intr for task in snapshot.tasks for intr in task.interrupts]
            if not interrupts:
                break
            item = interrupts[0].value
            if item.get("kind") == "clarification":
                questions = item.get("questions", [])
                clarification_questions.extend(questions)
                answers = {question: answer_for(question) for question in questions}
                human_answers.update(answers)
                graph.invoke(Command(resume=answers), config=config)
            elif item.get("kind") == "plan_approval":
                approved_plan = item.get("plan")
                graph.invoke(Command(resume={"approved": True}), config=config)
            else:
                raise RuntimeError(f"Unexpected graph interrupt: {item.get('kind')}")
        final_state = graph.get_state(config).values
        brief = final_state.get("market_brief")
        if brief is None or final_state.get("status") != "completed":
            raise RuntimeError(f"Live sample did not complete: {final_state.get('warnings') or final_state.get('errors')}")
        # Persist artifacts only after successful live retrieval and validation.
        (sample_dir / "market_brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
        (sample_dir / "market_brief.md").write_text(final_state["markdown_report"], encoding="utf-8")
        metadata = {
            "run_id": run_id,
            "thread_id": run_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "status": "completed",
            "source": "Adzuna API",
            "source_postings_returned": len(final_state.get("raw_postings", [])),
            "unique_postings_analysed": brief.relevant_postings,
            "search_attempts": final_state.get("search_attempt", 0),
            "models": {"main": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), "batch": os.getenv("GROQ_BATCH_MODEL", "openai/gpt-oss-20b")},
            "search_plan": approved_plan,
            "warnings": final_state.get("warnings", []),
            "answers_source": "Assessment example answers supplied for the ambiguous demo." if name == "ambiguous_request" else None,
        }
        (sample_dir / "run_metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if name == "ambiguous_request":
            (sample_dir / "clarification_questions.json").write_text(json.dumps({"questions": clarification_questions}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            (sample_dir / "human_answers.json").write_text(json.dumps({"answers": human_answers, "source": metadata["answers_source"]}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        database.save_run(run_id, request, "completed", final_state, brief.model_dump(mode="json"), final_state["markdown_report"])
        print(f"Completed with {brief.relevant_postings} unique postings; reports saved in {sample_dir.relative_to(ROOT)}.")
    finally:
        conn.close()


def main() -> None:
    load_dotenv(ROOT / ".env")
    if not all(os.getenv(key) for key in ("GROQ_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY")):
        raise SystemExit("Set GROQ_API_KEY, ADZUNA_APP_ID, and ADZUNA_APP_KEY in .env before generating real samples.")
    database.initialize_database()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", choices=("clear_request", "ambiguous_request", "both"), default="both")
    args = parser.parse_args()
    names = ("clear_request", "ambiguous_request") if args.sample == "both" else (args.sample,)
    for name in names:
        run_one(name)


if __name__ == "__main__":
    main()
