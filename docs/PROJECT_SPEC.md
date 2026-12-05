# Project Spec

## Pitch

Apply Flow is a local job-search assistant. It searches LinkedIn for roles, evaluates job descriptions against the candidate profile, saves opportunities locally, and can generate tailored resume files for review. The current workflow does not submit applications.

## Tools

1. **Search jobs** — search LinkedIn by role and location and collect up to five job cards.
2. **Read job details** — retrieve a public job description when the listing permits it.
3. **Score fit** — ask the local Ollama model to compare the job description with `about_me.md` and return a match percentage.
4. **Save and export jobs** — deduplicate by application link, save records in `jobs.db`, and export them to `jobs.json`.
5. **Generate a tailored resume** — use the saved job description and `about_me.md` to create a LaTeX resume, with optional PDF compilation.
6. **Answer from the local knowledge base** — retrieve passages from `about_me.md` and `docs/*.md`, cite their file and line ranges, and answer “I don't know” when the index has no sufficient evidence.

## Five golden tasks

These are end-to-end acceptance tasks for the intended user workflow.

1. **Search and save:** Ask for backend engineer roles in Dubai. The assistant searches once, reports saved results in plain language, and the discovered records appear in both `jobs.db` and `jobs.json`.
2. **Avoid duplicates:** Search again for a listing already in the database. The job remains a single database record and remains present in the JSON export.
3. **Handle unavailable details:** Search for a job whose description cannot be fetched. The search still completes, stores the listing and link, and reports that its description or match score is unavailable instead of failing the whole search.
4. **Review saved jobs:** Open the web UI and see saved titles, companies, locations, match scores, and links from the local database.
5. **Generate a resume:** Click **Generate resumes** after confirming the candidate profile and saved jobs are ready. The generator processes up to two saved jobs and writes the configured LaTeX/PDF artifacts under `resume/`.

## Planner and execution trace

The CLI and local web UI use the deterministic planner in `src/apply_for_job/planning.py`. Greetings receive an immediate fixed “Hello!” response with three capabilities; capabilities questions receive the same list without the greeting. Job searches route to the job-search role, and factual questions route to the knowledge base. Unsupported requests do not call a tool. Each response lists its bounded plan before execution; search plans cap listing collection at five and retain the existing deduplication behavior.

Capability questions such as “What can you do?” always list the same three functions: search and rank jobs against the profile, answer cited questions from the profile/project docs, and draft resumes tailored to saved job descriptions. This response does not invoke a model or role.

Knowledge questions use `src/apply_for_job/knowledge_base.py`. A local SQLite inverted index is saved under `.apply-flow/knowledge.db` and refreshed when an indexed source changes. Answers quote retrieved passages and include source paths and line ranges. The retriever abstains when it cannot find enough matching terms; it does not generate unsupported answers. The index covers the candidate profile and top-level project documentation only.

## MCP server

`src/apply_for_job/mcp_server.py` exposes `search_local_knowledge(question)` through the official Python MCP SDK using stdio. Install the optional `mcp` extra on Python 3.10 or newer and launch `apply-flow-mcp`. It provides the same local retrieval, citations, and abstention behavior as the CLI and web UI. It does not submit applications or contact external services.

Knowledge acceptance checks: ask for a fact present in the profile and confirm the answer cites its file and line range; ask about a fact absent from all indexed files and confirm the response is “I don't know”; edit an indexed file and confirm the next knowledge lookup refreshes the saved index.

The terminal prints a short plan and execution status with a trace ID, plus the LangSmith URL when available. The web UI displays only the assistant message. Observable events are appended to `.apply-flow/traces.jsonl` so the trace survives a restart. Records include the intent, event, status, timestamp, and trace ID; they exclude the full user message and private model reasoning. Trace write failures do not interrupt the workflow.

When the optional LangSmith SDK is installed and `LANGSMITH_TRACING=true` plus `LANGSMITH_API_KEY` are configured, CLI and web replies include the LangSmith run URL. The trace includes planner steps and role/retrieval spans; prompt and answer contents are redacted. Without credentials, LangSmith tracing stays inactive and normal local handling continues.

## Current limits

- LinkedIn may block or change its public job pages, so search and description extraction can return incomplete results.
- Resume generation currently processes only the first two saved jobs.
- Resume generation uses a local Ollama model and requires a usable `about_me.md`; PDF output also requires a system `pdflatex` executable when PDF compilation is enabled.
- Application submission is not part of the active search workflow.
