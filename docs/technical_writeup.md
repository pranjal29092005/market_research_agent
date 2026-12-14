# Technical write-up

## Architecture

Talent Market Scout uses a typed LangGraph state and explicit nodes for intake, clarity checks, clarification, search planning, approval, tool-based fetching, normalization, deduplication, and analysis. Conditional graph edges decide whether to ask for details, continue to search, broaden the query (up to two retries), or finish with the available evidence. The Adzuna tool is bound to Groq through LangChain. Python computes all numerical results; Pydantic validates the final brief.

## Human-in-the-loop

The graph uses `interrupt()` for clarification and search-plan approval. The API creates a stable run ID and uses it as the LangGraph `thread_id`. A SQLite checkpointer preserves paused graph state across process restarts; the API resumes with `Command(resume=...)`. Clarification is re-evaluated after each answer, asks at most two rounds, and stops for a revised request if the role or location remains unclear.

## Failure modes

Adzuna coverage is a limited sample and may include duplicates, missing fields, shortened descriptions, predicted salaries, and missing salary periods. Only explicitly non-predicted, annual salary records with a known currency contribute to pay statistics. Currency values are not pooled. Bounded retries handle timeouts and rate limits. Small samples receive low confidence, malformed narratives fall back to deterministic prose, and missing credentials produce a clear setup error.

## What's next

Persistent preference memory, additional permitted job-data sources, evaluation datasets, improved relevance ranking, deployment hardening, and broader automated assessment of market insight quality.
