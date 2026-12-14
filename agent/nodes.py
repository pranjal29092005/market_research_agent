"""LangGraph nodes for intake, human clarification, search, and analysis."""

from __future__ import annotations

import json
import os

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from schemas.models import SearchPlan
from services.deduplicator import deduplicate
from services.market_analyzer import analyze_market
from services.markdown_report import render_markdown
from services.normalizer import normalize_posting
from services.groq_limits import wait_for_budget
from tools.adzuna_client import AdzunaClient
from tools.jobs_tool import build_search_jobs_tool


class IntakeAssessment(BaseModel):
    role: str = Field(description="Specific job family and role")
    location: str = Field(description="City, region, and country scope")
    seniority: str | None = None
    experience: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    currency: str | None = None
    is_clear: bool
    questions: list[str] = Field(default_factory=list, max_length=3)


class BatchSkill(BaseModel):
    skill: str
    evidence_ids: list[str]


class BatchSkillExtraction(BaseModel):
    skills: list[BatchSkill] = Field(default_factory=list)


def llm() -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured. Copy .env.example to .env and add your key.")
    return ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0, api_key=api_key, max_tokens=1200, max_retries=3, reasoning_effort="low")


def batch_llm() -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured. Copy .env.example to .env and add your key.")
    return ChatGroq(model=os.getenv("GROQ_BATCH_MODEL", "openai/gpt-oss-20b"), temperature=0, api_key=api_key, max_tokens=900, max_retries=3, reasoning_effort="low")


def fallback_llm() -> ChatGroq:
    return ChatGroq(model=os.getenv("GROQ_FALLBACK_MODEL", "qwen/qwen3.8-27b"), temperature=0, api_key=os.getenv("GROQ_API_KEY"), max_retries=3)


def structured(model: ChatGroq, schema):
    primary = model.with_structured_output(schema, method="json_schema")
    return primary.with_fallbacks([fallback_llm().with_structured_output(schema)])


def intake_node(state: dict) -> dict:
    return {
        "role": state.get("role") or "",
        "location": state.get("location") or "",
        "seniority": state.get("seniority") or "",
        "experience": state.get("experience") or "",
        "employment_type": state.get("employment_type") or "",
        "work_mode": state.get("work_mode") or "",
        "currency": state.get("currency") or "",
        "target_postings": state.get("target_postings", 100),
        "clarification_round": 0,
        "clarification_answers": {},
        "raw_postings": [],
        "normalized_postings": [],
        "errors": [],
        "warnings": [],
        "search_attempt": 0,
        "status": "processing",
    }


def clarity_check_node(state: dict) -> dict:
    model = structured(llm(), IntakeAssessment)
    prior = json.dumps(state.get("clarification_answers", {}), ensure_ascii=False)
    messages = [
        SystemMessage(content="You are a careful recruiter intake assistant. Determine whether a job market search is actionable. A specific role and geographic scope are essential. Ask no more than three short questions, only for unresolved essentials. Do not infer an engineering specialty or city when absent. Respect answers already supplied. If the request remains unclear after two rounds, mark it unclear without repeating questions."),
        HumanMessage(content=f"Request: {state.get('original_request','')}\nKnown fields: {json.dumps({k: state.get(k) for k in ('role','location','seniority','experience','employment_type','work_mode','currency')})}\nClarification answers so far: {prior}\nClarification round: {state.get('clarification_round', 0)}"),
    ]
    wait_for_budget(os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), messages)
    response = model.invoke(messages)
    if not response.is_clear and state.get("clarification_round", 0) >= 2:
        return {"clarification_needed": False, "status": "needs_revised_request", "warnings": ["The role or location remained ambiguous after two clarification rounds. Please submit a more specific request."]}
    round_number = state.get("clarification_round", 0)
    if not response.is_clear:
        questions = response.questions[:3]
        history = list(dict.fromkeys([*state.get("clarification_question_history", []), *questions]))
        return {"role": response.role, "location": response.location, "seniority": response.seniority or "", "experience": response.experience or "", "employment_type": response.employment_type or "", "work_mode": response.work_mode or "", "currency": response.currency or "", "clarification_needed": True, "clarification_questions": questions, "clarification_question_history": history, "clarification_round": round_number + 1}
    return {"role": response.role, "location": response.location, "seniority": response.seniority or "", "experience": response.experience or "", "employment_type": response.employment_type or "", "work_mode": response.work_mode or "", "currency": response.currency or "", "clarification_needed": False}


def clarification_node(state: dict) -> dict:
    # This node has no side effects before interrupt: LangGraph replays it on resume.
    answers = interrupt({"kind": "clarification", "questions": state.get("clarification_questions", []), "round": state.get("clarification_round", 1)})
    if not isinstance(answers, dict):
        return {"status": "needs_revised_request", "warnings": ["Clarification answers must be submitted as a JSON object."]}
    return {"clarification_answers": {**state.get("clarification_answers", {}), **{str(k): str(v) for k, v in answers.items()}}, "messages": [HumanMessage(content=f"Clarification answers: {answers}")]}


def search_plan_node(state: dict) -> dict:
    model = structured(llm(), SearchPlan)
    messages = [
        SystemMessage(content="Create a practical Adzuna job search plan. Set country to a two-letter Adzuna country code. Use 1-4 concise title variants and enough pages for the requested target. Respect target_postings exactly. The hard target ceiling is 500. Do not claim the search is exhaustive."),
        HumanMessage(content=f"Request: {state['original_request']}\nResolved fields: {json.dumps({k: state.get(k) for k in ('role','location','seniority','experience','employment_type','work_mode','currency')})}\nRequested posting target: {state.get('target_postings', 100)}"),
    ]
    wait_for_budget(os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), messages)
    plan = model.invoke(messages)
    target = max(1, min(int(state.get("target_postings", 100)), 500))
    plan = plan.model_copy(update={"target_postings": target, "pages": max(plan.pages, min(10, (target + 49) // 50))})
    return {"search_plan": plan, "plan_approved": False}


def approve_plan_node(state: dict) -> dict:
    decision = interrupt({"kind": "plan_approval", "plan": state["search_plan"].model_dump(mode="json")})
    if decision is True or (isinstance(decision, dict) and decision.get("approved") is True):
        edits = decision.get("edits", {}) if isinstance(decision, dict) else {}
        plan = state["search_plan"].model_copy(update={k: v for k, v in edits.items() if k in {"role", "location", "country", "title_variants", "pages", "target_postings", "date_range_days"}})
        return {"search_plan": plan, "plan_approved": True}
    return {"status": "plan_declined", "warnings": ["The search plan was not approved."]}


def fetch_jobs_node(state: dict) -> dict:
    plan: SearchPlan = state["search_plan"]
    attempt = state.get("search_attempt", 0)
    client = AdzunaClient()
    search_tool = build_search_jobs_tool(client)
    # Bind the real Adzuna tool to Groq. The model selects the initial query; the
    # graph executes the returned call and applies the approved plan for bounded follow-ups.
    bound = llm().bind_tools([search_tool]).with_fallbacks([fallback_llm().bind_tools([search_tool])])
    messages = [
        SystemMessage(content="Use the search_jobs tool now to fetch live job ads. Start with the most specific approved title and exact location. Never answer with invented postings."),
        HumanMessage(content=f"Approved search plan: {plan.model_dump_json()} Search attempt {attempt + 1} of 3."),
    ]
    wait_for_budget(os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), messages)
    answer = bound.invoke(messages)
    calls = getattr(answer, "tool_calls", []) or []
    fetched: list[dict] = []
    requested: set[tuple[str, int]] = set()
    if calls:
        for call in calls[:1]:
            args = dict(call.get("args") or {})
            args.setdefault("location", plan.location)
            args.setdefault("country", plan.country)
            args.setdefault("query", plan.title_variants[0] if plan.title_variants else plan.role)
            args.setdefault("page", 1)
            args["page"] = max(1, min(int(args.get("page", 1)), plan.pages))
            requested.add((str(args["query"]), args["page"]))
            fetched.extend(search_tool.invoke(args))
    else:
        # Providers may return no tool call despite the binding; execute the approved
        # plan through the same LangChain tool and record this transparent fallback.
        title = plan.title_variants[0] if plan.title_variants else plan.role
        requested.add((title, 1))
        fetched.extend(search_tool.invoke({"query": title, "location": plan.location, "country": plan.country, "page": 1}))
    # Search sequentially (one request at a time) to stay within free API quotas.
    titles = plan.title_variants or [plan.role]
    for title in titles:
        for page in range(1, plan.pages + 1):
            if (title, page) in requested:
                continue
            fetched.extend(search_tool.invoke({"query": title, "location": plan.location, "country": plan.country, "page": page}))
            requested.add((title, page))
            if len(state.get("raw_postings", [])) + len(fetched) >= plan.target_postings:
                break
        if len(state.get("raw_postings", [])) + len(fetched) >= plan.target_postings:
            break
    fetched = fetched[: max(0, plan.target_postings - len(state.get("raw_postings", [])))]
    prior = state.get("raw_postings", [])
    return {"raw_postings": prior + fetched, "search_attempt": attempt + 1, "warnings": ([] if calls else ["Groq did not return a tool call; the approved search plan was executed directly through the Adzuna LangChain tool."])}


def normalize_jobs_node(state: dict) -> dict:
    seen = set()
    rows = []
    for row in state.get("raw_postings", []):
        source_key = str(row.get("id") or "")
        if source_key and source_key in seen:
            continue
        if source_key:
            seen.add(source_key)
        rows.append(normalize_posting(row, f"JOB-{len(rows) + 1:04d}"))
    return {"normalized_postings": rows}


def deduplicate_node(state: dict) -> dict:
    return {"normalized_postings": deduplicate(state.get("normalized_postings", []))}


def broaden_search_node(state: dict) -> dict:
    plan: SearchPlan = state["search_plan"]
    attempt = state.get("search_attempt", 0)
    # Each retry intentionally broadens title wording; geography stays fixed so
    # the search does not silently change the user's market.
    broad_role = " ".join(plan.role.split()[-2:]) if attempt >= 2 else plan.role
    broader = plan.model_copy(update={"title_variants": list(dict.fromkeys([broad_role, *plan.title_variants])), "location": plan.location})
    warnings = state.get("warnings", [])
    if attempt >= 3:
        warnings = [*warnings, "The search retry limit was reached; analysis uses the available sample."]
    return {"search_plan": broader, "warnings": warnings}


def analyze_market_node(state: dict) -> dict:
    postings = state.get("normalized_postings", [])
    narrative = {}
    extra_skills: dict[str, list[str]] = {}
    # Extract in compact batches of 25, sequentially. Python verifies every
    # candidate against the cited posting text before it can affect percentages.
    extraction_warnings = []
    extractor = structured(batch_llm(), BatchSkillExtraction)
    for offset in range(0, len(postings), 25):
        batch = postings[offset:offset + 25]
        compact = [{"id": p["evidence_id"], "title": p["title"], "description": p["description"][:500]} for p in batch]
        messages = [
            SystemMessage(content="Extract concrete technical or business skills explicitly named in these job records. Return a skill only with the IDs of records where its name appears literally in the title or description. No invented skill, statistic, or extrapolation."),
            HumanMessage(content=json.dumps(compact, ensure_ascii=False)),
        ]
        try:
            wait_for_budget(os.getenv("GROQ_BATCH_MODEL", "openai/gpt-oss-20b"), messages, output_reserve=350)
            result = extractor.invoke(messages)
        except Exception as exc:
            extraction_warnings.append(f"Small-model skill extraction failed for postings {offset + 1}-{offset + len(batch)}; dictionary-based skills were retained ({type(exc).__name__}).")
            continue
        by_id = {p["evidence_id"]: f"{p['title']} {p['description']}".casefold() for p in batch}
        for item in result.skills:
            skill = item.skill.strip()
            if not skill or len(skill) > 60:
                continue
            valid_ids = [eid for eid in item.evidence_ids if eid in by_id and skill.casefold() in by_id[eid]]
            if valid_ids:
                extra_skills.setdefault(skill, []).extend(valid_ids)
    if postings:
        compact = [{"id": p["evidence_id"], "title": p["title"], "company": p["company"], "location": p["location"], "description": p["description"][:500]} for p in postings[:25]]
        messages = [
                SystemMessage(content="Write cautious qualitative market narrative only. Do not compute, repeat or invent counts, percentages, salary values, or statistics. Every finding must be grounded in the supplied evidence IDs. Return a concise 2-3 sentence summary."),
                HumanMessage(content=f"Role: {state.get('role')}\nLocation: {state.get('location')}\nEvidence: {json.dumps(compact, ensure_ascii=False)}"),
        ]
        try:
            wait_for_budget(os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), messages)
            response = llm().with_fallbacks([fallback_llm()]).invoke(messages)
            text = str(response.content).strip()
            if text:
                narrative = {"summary": text[:1200]}
            else:
                extraction_warnings.append("Groq returned an empty narrative; deterministic summary was used.")
        except Exception as exc:
            extraction_warnings.append(f"Groq narrative generation failed; deterministic summary was used ({type(exc).__name__}).")
    brief = analyze_market(state, narrative, extra_skills)
    return {"analysis": {"posting_count": brief.relevant_postings}, "market_brief": brief, "markdown_report": render_markdown(brief), "warnings": [*state.get("warnings", []), *extraction_warnings], "status": "completed"}
