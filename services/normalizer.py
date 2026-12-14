"""Normalize Adzuna payloads without discarding source evidence."""

from __future__ import annotations

from datetime import datetime, timezone


def normalize_posting(row: dict, evidence_id: str) -> dict:
    company = row.get("company") or {}
    location = row.get("location") or {}
    salary_period = row.get("salary_period") or row.get("period")
    created = row.get("created")
    return {
        "evidence_id": evidence_id,
        "source": "Adzuna",
        "source_id": str(row.get("id") or ""),
        "title": str(row.get("title") or "Unknown title").strip(),
        "company": str(company.get("display_name") or "Unknown employer").strip(),
        "location": str(location.get("display_name") or "Unknown location").strip(),
        "description": str(row.get("description") or "").strip(),
        "salary_min": _number(row.get("salary_min")),
        "salary_max": _number(row.get("salary_max")),
        "salary_is_predicted": row.get("salary_is_predicted"),
        # Adzuna usually omits an explicit pay period. Unknown periods stay excluded.
        "salary_period": _period(salary_period),
        "currency": str(row.get("salary_currency") or "").upper() or None,
        "created": _iso_date(created),
        "url": str(row.get("redirect_url") or ""),
        "category": (row.get("category") or {}).get("label"),
        "raw": row,
    }


def _number(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _period(value):
    if not value:
        return None
    text = str(value).casefold()
    if any(part in text for part in ("year", "annual", "per annum")):
        return "annual"
    if "month" in text:
        return "monthly"
    if any(part in text for part in ("hour", "day", "week")):
        return "non-annual"
    return None


def _iso_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None
