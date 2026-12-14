"""Public API and report models shared by the agent and web service."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HiringRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    request: str = Field(min_length=3, max_length=500)
    role: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    seniority: str | None = Field(default=None, max_length=80)
    experience: str | None = Field(default=None, max_length=80)
    employment_type: str | None = Field(default=None, max_length=80)
    work_mode: str | None = Field(default=None, max_length=80)
    currency: str | None = Field(default=None, max_length=8)
    target_postings: int = Field(default=100, ge=1, le=500)


class SearchPlan(BaseModel):
    role: str
    location: str
    title_variants: list[str] = Field(default_factory=list)
    country: str = Field(default="gb", pattern="^[a-z]{2}$")
    pages: int = Field(default=2, ge=1, le=10)
    target_postings: int = Field(default=100, ge=1, le=500)
    date_range_days: int = Field(default=90, ge=1, le=365)


class SalaryAnalysis(BaseModel):
    currency: str | None = None
    period: str = "annual"
    minimum: float | None = None
    median: float | None = None
    percentile_25: float | None = None
    percentile_75: float | None = None
    maximum: float | None = None
    disclosure_rate: float = 0
    predicted_salary_count: int = 0
    unverified_salary_count: int = 0
    verified_salary_count: int = 0
    indicative_band: str | None = None
    indicative_basis: str | None = None


class SkillInsight(BaseModel):
    skill: str
    posting_count: int
    percentage: float
    evidence_ids: list[str]


class EmployerInsight(BaseModel):
    company: str
    posting_count: int
    percentage: float
    evidence_ids: list[str]


class MarketInsight(BaseModel):
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    evidence_count: int
    evidence_ids: list[str]
    explanation: str


class Recommendations(BaseModel):
    suggested_job_title: str
    salary_band: str
    top_skills: list[str]
    rationale: str


class RunNotes(BaseModel):
    questions_asked: list[str] = Field(default_factory=list)
    answers_received: list[str] = Field(default_factory=list)
    postings_analysed: int
    search_attempts: int
    assumptions: list[str] = Field(default_factory=list)


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    total_postings: int
    relevant_postings: int
    salary: SalaryAnalysis
    top_skills: list[SkillInsight]
    top_employers: list[EmployerInsight]
    insights: list[MarketInsight]
    recommendations: Recommendations
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str
    run_notes: RunNotes
    limitations: list[str] = Field(default_factory=list)
    evidence: list[dict] = Field(default_factory=list)


class ClarificationAnswer(BaseModel):
    answers: dict[str, str] = Field(min_length=1)


class PlanApproval(BaseModel):
    approved: bool
    edits: dict[str, str] = Field(default_factory=dict)
