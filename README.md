# Talent Market Scout

Talent Market Scout is a human-in-the-loop market research agent for recruiting teams. Give it a hiring role and location; it checks that the request is specific, asks clarifying questions when needed, gathers live Adzuna postings, and creates an evidence-backed market brief.

> **Assessment submission status:** Both included sample reports were generated from real Adzuna results on 2026-12-14. The ambiguous sample uses the assessment's example answers and labels them as such. The app uses a single-user local setup and is not hardened for public deployment.

## What it does

- Uses a typed LangGraph `StateGraph` with clarity, clarification, search-plan, plan approval, fetch, normalization, deduplication, retry, and analysis steps.
- Pauses using LangGraph `interrupt()` and resumes the same run with `Command(resume=...)`. SQLite checkpoints preserve the thread between service restarts.
- Binds a LangChain `search_jobs` tool to Groq; that tool calls the Adzuna API. Searches can broaden up to two times after the initial attempt.
- Computes salary, skill, employer, and posting statistics in Python. Salary medians and quartiles use one midpoint per verified posting. Predicted, unverified, unsupported-period, or mixed-currency pay is excluded from verified salary results.
- Produces validated JSON and readable Markdown with confidence labels and posting evidence IDs.
- Provides a FastAPI interface, SQLite run history, a command-line fallback, and a React dashboard.
- Uses `openai/gpt-oss-120b` for intake, planning, and tool selection, `openai/gpt-oss-20b` for sequential 25-posting skill batches, and `qwen/qwen3.8-27b` as a structured-output/model fallback.

## Architecture

```mermaid
flowchart TD
    A([Start]) --> B[Intake]
    B --> C{Request clear?}
    C -- No --> D[Clarification interrupt]
    D --> C
    C -- Yes --> E[Plan search]
    E --> F[Human plan approval]
    F -- Approved --> G[Groq tool call: Adzuna search]
    F -- Declined --> Z([End])
    G --> H[Normalize and assign evidence IDs]
    H --> I[Deduplicate]
    I --> J{At least 20 postings or 2 retries used?}
    J -- No --> K[Broaden search]
    K --> G
    J -- Yes --> L[Python statistics + qualitative narrative]
    L --> M[Validate with Pydantic]
    M --> N[JSON and Markdown brief]
```

The confidence bands are internal heuristics: High at 30 or more postings, Medium at 10–29, and Low below 10. They are not statistically validated probabilities. Low posting counts do not alone imply a talent shortage. Skill rates describe only the returned descriptions, which Adzuna may shorten.

## Requirements and setup

- Python 3.11 or newer
- Node.js 20 or newer for the React dashboard
- A Groq API key and Adzuna application ID/key for live runs

Create an environment and install dependencies:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GROQ_API_KEY`, `GROQ_MODEL`, `ADZUNA_APP_ID`, and `ADZUNA_APP_KEY` in `.env`. The example defaults to Adzuna's `gb` country code; update `ADZUNA_COUNTRY` or the generated search plan for another supported country. Never commit `.env` or API keys.

## Run the application

On Windows, use the included launchers after completing setup:

```bat
start.bat
stop.bat
```

The launcher keeps service processes hidden, writes logs under `logs/`, and tracks only the processes it starts under the ignored `.runtime/` directory. It checks for the local Python environment, `.env`, and Node dependencies before launching. The URLs are `http://127.0.0.1:8000` for the API and `http://127.0.0.1:5173` for the dashboard.

Start the API:

```powershell
uvicorn api:app --reload
```

Start the dashboard in another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Or use the CLI without the dashboard:

```powershell
python main.py "Data Analyst jobs in Bangalore, India."
```

The app asks for approval of its proposed search plan before making searches. The CLI writes reports under `output/`; the API and dashboard retain run history and report data in `talent_market_scout.db` (or `DATABASE_PATH`). `GET /health` provides a basic health check. Interactive API routes are documented at `/docs` when the server is running.

## API outline

- `POST /api/runs` — start a run with `{"request":"Data Analyst jobs in Bangalore, India","target_postings":100}`. The target defaults to 100 and supports up to 500 records, analyzed sequentially in small batches.
- `GET /api/runs` — list recent run summaries.
- `DELETE /api/runs/{run_id}` — delete a saved scan and its checkpoint.
- `GET /api/runs/{run_id}` — inspect current status, pause details, or report.
- `POST /api/runs/{run_id}/clarification` — resume with `{"answers":{"question":"answer"}}`.
- `POST /api/runs/{run_id}/plan` — resume plan approval with `{"approved":true,"edits":{}}`.

## Samples and testing

Both assessment sample folders include JSON and Markdown reports generated from live Adzuna API results. The ambiguous run's actual graph questions and example answers are saved alongside the report. Metadata records the run, models, search plan, and source counts. Recreate them using the assessment examples with:

```powershell
python scripts/run_assessment_samples.py --sample both
```

Run automated tests with:

```powershell
pytest -q
```

Tests use local data and do not call paid or external APIs. After configuring credentials, run the two sample inputs through the CLI to generate genuine outputs.

## Limitations and next steps

- Adzuna coverage, pagination, rate limits, salary disclosures, and description completeness limit the claims the report can make. Counts are retrieved sample counts, not all vacancies in the labor market.
- The configured Groq limit guard runs batches sequentially, estimates token use below 7,200 tokens/minute and 190,000 tokens/day, and stops at 28 requests/minute and 950 requests/day to leave room under the supplied free-tier limits. Estimated usage is persisted in SQLite; long analyses may wait for the rolling-minute budget to reset.
- Adzuna does not always provide a reliable salary period or currency. The app excludes values it cannot verify instead of converting or pooling them.
- When verified pay is unavailable for Bangalore Data Analyst searches, the report may show a separate ₹6–8 LPA indicative planning benchmark. It is external directional guidance and is never counted as Adzuna salary disclosure.
- The default API runs a single local user. Add authentication, deployment hardening, API-level throttling, data-retention controls, and monitoring before public deployment.
- The database retains run and report history locally. Job descriptions are retained in graph checkpoints for evidence and may contain source text; configure retention appropriately before sharing a deployment.
- Future work: preference memory, permitted additional job sources, relevance-ranking evaluation, and a deployment-ready security review.

## Assessment deliverables

- One-page technical explanation: [`docs/technical_writeup.md`](docs/technical_writeup.md)
- Demo outline: [`docs/demo_script.md`](docs/demo_script.md)
- Submission readiness checklist: [`docs/submission_checklist.md`](docs/submission_checklist.md)
