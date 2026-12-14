"""Typed state passed between LangGraph nodes."""

from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages

from schemas.models import MarketBrief, SearchPlan


class ScoutState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    original_request: str
    role: str
    location: str
    seniority: str
    experience: str
    employment_type: str
    work_mode: str
    currency: str
    target_postings: int
    clarification_needed: bool
    clarification_questions: list[str]
    clarification_question_history: list[str]
    clarification_answers: dict[str, str]
    clarification_round: int
    plan_approved: bool
    search_plan: SearchPlan
    search_attempt: int
    raw_postings: list[dict]
    normalized_postings: list[dict]
    analysis: dict
    market_brief: MarketBrief
    markdown_report: str
    errors: list[str]
    warnings: list[str]
    status: str
