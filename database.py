"""SQLite storage for run metadata and final reports."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def database_path() -> str:
    path = Path(os.getenv("DATABASE_PATH", "./talent_market_scout.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


@contextmanager
def connect():
    conn = sqlite3.connect(database_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database() -> None:
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            original_request TEXT NOT NULL,
            status TEXT NOT NULL,
            state_json TEXT NOT NULL DEFAULT '{}',
            brief_json TEXT,
            markdown_report TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")


def save_run(run_id: str, request: str, status: str, state: dict, brief: dict | None = None, markdown: str | None = None) -> None:
    state_json = json.dumps(state, ensure_ascii=False, default=str)
    brief_json = json.dumps(brief, ensure_ascii=False) if brief is not None else None
    with connect() as conn:
        conn.execute("""INSERT INTO runs(run_id, original_request, status, state_json, brief_json, markdown_report)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET status=excluded.status, state_json=excluded.state_json,
            brief_json=excluded.brief_json, markdown_report=excluded.markdown_report, updated_at=CURRENT_TIMESTAMP""",
            (run_id, request, status, state_json, brief_json, markdown))


def get_run(run_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["state"] = json.loads(data.pop("state_json"))
    data["brief"] = json.loads(data.pop("brief_json")) if data.get("brief_json") else None
    return data


def delete_run(run_id: str) -> bool:
    """Delete one stored run and report whether it existed."""
    with connect() as conn:
        cursor = conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
    return cursor.rowcount > 0


def list_runs(limit: int = 50) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT run_id, original_request, status, created_at, updated_at FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]
