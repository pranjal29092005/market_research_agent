import pytest

import services.groq_limits as limits


def test_daily_groq_budget_is_persisted_and_enforced(monkeypatch, tmp_path):
    db_file = tmp_path / "usage.sqlite3"
    monkeypatch.setattr(limits, "database_path", lambda: str(db_file))
    monkeypatch.setattr(limits, "_DAILY_REQUESTS", 1)
    monkeypatch.setattr(limits, "_DAILY_TOKENS", 10_000)
    limits.wait_for_budget("test-model", ["tiny prompt"], output_reserve=1)
    with pytest.raises(RuntimeError, match="daily Groq budget"):
        limits.wait_for_budget("test-model", ["tiny prompt"], output_reserve=1)
