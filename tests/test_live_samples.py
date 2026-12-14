import json
from pathlib import Path

from schemas.models import MarketBrief


def test_committed_sample_reports_are_live_and_evidence_resolves():
    root = Path(__file__).resolve().parents[1] / "samples"
    for name in ("clear_request", "ambiguous_request"):
        folder = root / name
        brief = MarketBrief.model_validate_json((folder / "market_brief.json").read_text(encoding="utf-8"))
        metadata = json.loads((folder / "run_metadata.json").read_text(encoding="utf-8"))
        assert metadata["status"] == "completed"
        assert metadata["source"] == "Adzuna API"
        assert brief.relevant_postings > 0
        known_ids = {record["evidence_id"] for record in brief.evidence}
        cited_ids = [eid for insight in brief.insights for eid in insight.evidence_ids]
        cited_ids.extend(eid for skill in brief.top_skills for eid in skill.evidence_ids)
        cited_ids.extend(eid for company in brief.top_employers for eid in company.evidence_ids)
        assert set(cited_ids).issubset(known_ids)
        assert str(brief.relevant_postings) in (folder / "market_brief.md").read_text(encoding="utf-8")


def test_ambiguous_sample_records_example_answers_transparently():
    folder = Path(__file__).resolve().parents[1] / "samples" / "ambiguous_request"
    questions = json.loads((folder / "clarification_questions.json").read_text(encoding="utf-8"))
    answers = json.loads((folder / "human_answers.json").read_text(encoding="utf-8"))
    assert questions["questions"]
    assert answers["source"] == "Assessment example answers supplied for the ambiguous demo."
