"""Sequential per-model request/token budget guard for the stated free quotas."""

from __future__ import annotations

import math
import sqlite3
import threading
import time
from database import database_path


_WINDOW_SECONDS = 60.0
_MAX_REQUESTS = 28  # Stay below the 30 rpm account ceiling.
_MAX_TOKENS = 7_200  # Reserve headroom under the stated 8,000 tpm ceiling.
_DAILY_REQUESTS = 950
_DAILY_TOKENS = 190_000
_lock = threading.Lock()


def wait_for_budget(model: str, messages, output_reserve: int = 300) -> None:
    """Reserve estimated per-model request/token budgets before one sequential call."""
    content_size = sum(len(str(getattr(message, "content", message))) for message in messages)
    estimate = max(1, math.ceil(content_size / 4) + output_reserve)
    if estimate > _MAX_TOKENS:
        raise ValueError(f"Estimated prompt for {model} exceeds the configured per-minute token budget.")
    with _lock:
        conn = sqlite3.connect(database_path(), timeout=30)
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS groq_usage (model TEXT NOT NULL, recorded_at REAL NOT NULL, estimated_tokens INTEGER NOT NULL)")
            while True:
                now = time.time()
                conn.execute("DELETE FROM groq_usage WHERE recorded_at < ?", (now - 86_400,))
                daily_requests, daily_tokens = conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(estimated_tokens), 0) FROM groq_usage WHERE model = ?",
                    (model,),
                ).fetchone()
                if daily_requests >= _DAILY_REQUESTS or daily_tokens + estimate > _DAILY_TOKENS:
                    conn.commit()
                    raise RuntimeError(f"The estimated daily Groq budget for {model} is exhausted. Try again after the rolling 24-hour window resets.")
                recent_requests, recent_tokens, oldest = conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(estimated_tokens), 0), MIN(recorded_at) FROM groq_usage WHERE model = ? AND recorded_at >= ?",
                    (model, now - _WINDOW_SECONDS),
                ).fetchone()
                if recent_requests < _MAX_REQUESTS and recent_tokens + estimate <= _MAX_TOKENS:
                    conn.execute("INSERT INTO groq_usage(model, recorded_at, estimated_tokens) VALUES (?, ?, ?)", (model, now, estimate))
                    conn.commit()
                    return
                wait = min(_WINDOW_SECONDS, max(0.1, _WINDOW_SECONDS - (now - oldest) + 0.1))
                conn.commit()
                time.sleep(wait)
        finally:
            conn.close()
