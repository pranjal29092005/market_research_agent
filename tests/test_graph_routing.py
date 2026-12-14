from agent.graph import route_after_approval, route_after_clarity, route_after_volume


def test_clear_request_skips_clarification():
    assert route_after_clarity({"clarification_needed": False}) == "plan"


def test_ambiguous_request_interrupts_for_clarification():
    assert route_after_clarity({"clarification_needed": True}) == "clarify"


def test_search_retries_stop_at_three_attempts():
    assert route_after_volume({"normalized_postings": [], "search_attempt": 1}) == "broaden"
    assert route_after_volume({"normalized_postings": [], "search_attempt": 2}) == "broaden"
    assert route_after_volume({"normalized_postings": [], "search_attempt": 3}) == "analysis"


def test_plan_must_be_approved_before_search():
    assert route_after_approval({"plan_approved": False}) == "end"
    assert route_after_approval({"plan_approved": True}) == "fetch"
