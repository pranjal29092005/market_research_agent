from schemas.models import HiringRequest
from services.market_analyzer import analyze_market
from services.markdown_report import render_markdown


def test_empty_results_produce_valid_transparent_brief():
    brief = analyze_market({"role": "Data Analyst", "location": "Bangalore", "raw_postings": [], "normalized_postings": [], "search_attempt": 3})
    assert brief.relevant_postings == 0
    assert brief.salary.median is None
    assert "No matching postings" in brief.run_notes.assumptions[0]
    assert "0 unique postings" in render_markdown(brief)
    assert brief.salary.indicative_band == "₹6–8 LPA"
    assert "not verified" in (brief.salary.indicative_basis or "")


def test_request_schema_rejects_empty_request():
    try:
        HiringRequest(request=" ")
    except ValueError:
        return
    raise AssertionError("blank hiring requests should be rejected")
