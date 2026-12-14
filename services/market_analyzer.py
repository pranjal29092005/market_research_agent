"""Create a validated, evidence-backed market brief from normalized records."""

from __future__ import annotations

from schemas.models import MarketBrief, MarketInsight, Recommendations, RunNotes
from services.demand_analyzer import analyze_employers, confidence_for, demand_insights
from services.salary_analyzer import analyze_salary
from services.skills_analyzer import extract_skills


def indicative_salary(role: str, location: str) -> tuple[str | None, str | None]:
    """Return a clearly labelled planning benchmark when source pay is sparse."""
    role_text = role.casefold()
    location_text = location.casefold()
    if "data analyst" in role_text and any(place in location_text for place in ("bangalore", "bengaluru")):
        return "₹6–8 LPA", "Indicative Bangalore benchmark; not verified from returned postings."
    return None, None


def analyze_market(state: dict, narrative: dict | None = None, extra_skill_evidence: dict[str, list[str]] | None = None) -> MarketBrief:
    postings = state.get("normalized_postings", [])
    role = state.get("role") or "Unspecified role"
    location = state.get("location") or "Unspecified location"
    salary = analyze_salary(postings, state.get("currency"))
    salary.indicative_band, salary.indicative_basis = indicative_salary(role, location)
    skills = extract_skills(postings, extra_evidence=extra_skill_evidence)
    employers = analyze_employers(postings)
    insights, outlook, outlook_reason = demand_insights(postings)
    if salary.verified_salary_count:
        salary_ids = [p["evidence_id"] for p in postings if p.get("salary_is_predicted") is False and p.get("salary_period") == "annual" and p.get("currency") == salary.currency]
        insights.append(MarketInsight(
            finding=f"Verified annual salary median: {salary.median:,.0f} {salary.currency}.",
            confidence=confidence_for(salary.verified_salary_count), evidence_count=len(salary_ids), evidence_ids=salary_ids,
            explanation="Only source records explicitly marked non-predicted with a verified annual period and a single currency are included."))

    summary = (narrative or {}).get("summary") or f"The search found {len(postings)} unique postings for {role} in {location}. This API sample is directional; salary and skill findings depend on the completeness of the returned source records."
    explanation = (narrative or {}).get("outlook_reason") or outlook_reason
    assumptions = []
    if not postings:
        assumptions.append("No matching postings were returned; market conclusions are unavailable.")
    if any(not p.get("description") for p in postings):
        assumptions.append("Some source descriptions were missing.")
    plan = state.get("search_plan")
    title = (plan.title_variants[0] if plan and plan.title_variants else role)
    salary_band = "Insufficient verified annual salary data"
    if salary.verified_salary_count and salary.minimum is not None and salary.maximum is not None:
        salary_band = f"{salary.minimum:,.0f}–{salary.maximum:,.0f} {salary.currency} annually"
    questions = state.get("clarification_question_history", state.get("clarification_questions", []))
    answers = state.get("clarification_answers", {})
    return MarketBrief(
        role=role, location=location, summary=summary,
        total_postings=len(state.get("raw_postings", postings)), relevant_postings=len(postings),
        salary=salary, top_skills=skills, top_employers=employers, insights=insights,
        recommendations=Recommendations(suggested_job_title=title, salary_band=salary_band, top_skills=[s.skill for s in skills[:5]], rationale="Use the observed postings and pay data as directional guidance; the report does not extrapolate beyond the API sample."),
        hiring_outlook=outlook, outlook_reason=explanation,
        run_notes=RunNotes(questions_asked=questions, answers_received=list(answers.values()), postings_analysed=len(postings), search_attempts=state.get("search_attempt", 0) + 1, assumptions=assumptions),
        limitations=["Adzuna results are a sample, not total market vacancy counts.", "Skill frequencies reflect available descriptions, which may be shortened.", "Predicted, unverified, non-annual, or mixed-currency salaries are excluded from disclosed compensation statistics.", "Confidence labels are internal heuristics, not statistical probabilities."],
        evidence=[{k: p.get(k) for k in ("evidence_id", "source", "source_id", "title", "company", "location", "created", "url")} for p in postings],
    )
