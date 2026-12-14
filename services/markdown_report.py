"""Render the validated brief without recomputing any report values."""

from schemas.models import MarketBrief


def render_markdown(brief: MarketBrief) -> str:
    salary = brief.salary
    lines = [f"# Talent Market Brief: {brief.role}", "", f"**Location:** {brief.location}", "", brief.summary, "",
             "## Hiring outlook", f"**{brief.hiring_outlook}** — {brief.outlook_reason}", "",
             "## Market snapshot", f"- Unique relevant postings: {brief.relevant_postings}",
             f"- Pay disclosure: {salary.disclosure_rate:.1f}% ({salary.verified_salary_count} verified annual records)"]
    if salary.median is not None:
        lines.extend([f"- Verified annual salary range: {salary.minimum:,.0f}–{salary.maximum:,.0f} {salary.currency}",
                      f"- Median: {salary.median:,.0f} {salary.currency}; middle 50%: {salary.percentile_25:,.0f}–{salary.percentile_75:,.0f} {salary.currency}"])
    else:
        lines.append("- Salary: insufficient verified annual salary data")
        if salary.indicative_band:
            lines.append(f"- Indicative planning range: {salary.indicative_band} ({salary.indicative_basis})")
    lines += [f"- Predicted salary records excluded: {salary.predicted_salary_count}", f"- Unverified or unsupported-period salary records excluded: {salary.unverified_salary_count}", "", "## Most mentioned skills"]
    lines += [f"- {s.skill}: {s.posting_count}/{brief.relevant_postings} postings ({s.percentage:.1f}%) — {', '.join(s.evidence_ids)}" for s in brief.top_skills] or ["- No skills could be extracted from the returned descriptions."]
    lines += ["", "## Top employers"]
    lines += [f"- {e.company}: {e.posting_count} postings — {', '.join(e.evidence_ids)}" for e in brief.top_employers] or ["- Employer names were unavailable."]
    lines += ["", "## Evidence-backed insights"]
    lines += [f"- **{i.confidence}** ({i.evidence_count} postings; {', '.join(i.evidence_ids)}): {i.finding} {i.explanation}" for i in brief.insights]
    lines += ["", "## Recommendation", f"- Suggested title: {brief.recommendations.suggested_job_title}", f"- Salary guidance: {brief.recommendations.salary_band}", f"- Skills to highlight: {', '.join(brief.recommendations.top_skills) or 'Not enough evidence'}", f"- Rationale: {brief.recommendations.rationale}", "", "## Run notes", f"- Postings analysed: {brief.run_notes.postings_analysed}", f"- Search attempts: {brief.run_notes.search_attempts}"]
    if brief.run_notes.questions_asked:
        lines.append(f"- Questions asked: {'; '.join(brief.run_notes.questions_asked)}")
    if brief.run_notes.answers_received:
        lines.append(f"- Answers: {'; '.join(brief.run_notes.answers_received)}")
    if brief.run_notes.assumptions:
        lines.append(f"- Assumptions: {'; '.join(brief.run_notes.assumptions)}")
    lines += ["", "## Limitations", *[f"- {item}" for item in brief.limitations]]
    return "\n".join(lines) + "\n"
