"""Deterministic employer, recency, confidence and outlook analysis."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from schemas.models import EmployerInsight, MarketInsight


def analyze_employers(postings: list[dict], limit: int = 10) -> list[EmployerInsight]:
    groups: dict[str, list[str]] = defaultdict(list)
    names = {}
    for p in postings:
        company = p.get("company") or "Unknown employer"
        key = " ".join(company.casefold().split())
        if key != "unknown employer":
            groups[key].append(p["evidence_id"])
            names[key] = company
    total = max(len(postings), 1)
    return [EmployerInsight(company=names[key], posting_count=len(ids), percentage=round(len(ids) / total * 100, 1), evidence_ids=ids)
            for key, ids in sorted(groups.items(), key=lambda pair: (-len(pair[1]), names[pair[0]].casefold()))[:limit]]


def confidence_for(count: int) -> str:
    return "High" if count >= 30 else "Medium" if count >= 10 else "Low"


def demand_insights(postings: list[dict]) -> tuple[list[MarketInsight], str, str]:
    count = len(postings)
    ids = [p["evidence_id"] for p in postings]
    recent_cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    recent_ids = []
    for p in postings:
        try:
            if datetime.fromisoformat(p["created"]) >= recent_cutoff:
                recent_ids.append(p["evidence_id"])
        except (TypeError, ValueError, KeyError):
            pass
    insights = [MarketInsight(finding=f"{count} unique postings were retrieved and matched the search.", confidence=confidence_for(count), evidence_count=count, evidence_ids=ids, explanation="This is the observed API sample, not an estimate of all market vacancies.")]
    if recent_ids:
        insights.append(MarketInsight(finding=f"{len(recent_ids)} of {count} postings were created in the last 30 days.", confidence=confidence_for(len(recent_ids)), evidence_count=len(recent_ids), evidence_ids=recent_ids, explanation="Recency is calculated from source posting timestamps."))
    employer_count = len({p.get("company") for p in postings if p.get("company") and p["company"] != "Unknown employer"})
    outlook = "Competitive"
    if count >= 40 and employer_count >= 15:
        reason = f"The observed postings span {employer_count} employers, showing broad hiring demand. Job ads do not measure candidate supply, so this is not a scarcity estimate."
    elif count < 10:
        reason = "The sample is too small to distinguish market conditions. Treat this as directional and expand the search before making a hiring-market claim."
    else:
        reason = f"The sample contains {count} postings across {employer_count} identified employers. Posting data do not measure candidate supply, so the outlook is conservatively classified as Competitive."
    return insights, outlook, reason
