# Capability Map

## Current capabilities

| Capability | Entry point | Output | Current boundary |
|---|---|---|---|
| Interactive job search | Web UI chat or terminal CLI | Search summary | LinkedIn page structure and availability can change |
| Job detail extraction and fit scoring | Search subagent | Description and percentage | Missing descriptions/profile data prevent a useful score |
| Durable job storage | SQLite search workflow | `jobs.db` and `jobs.json` | Local files; no cross-device sync |
| Saved job review | Web UI | Local job cards | Requires the local UI server |
| Resume generation | UI button or Python module | `.tex` and optional `.pdf` files under `resume/` | Currently processes at most two jobs |
| MCP knowledge lookup | `apply-flow-mcp` stdio server | Cited passages or “I don't know” | Optional MCP SDK install; searches only local profile and project docs |
| LangSmith request tracing | CLI or web chat with tracing configured | Planner/role spans and a trace URL | Optional SDK, API key, network access; user inputs and outputs are redacted |

## Repairs recorded

### Repair 1: JSON resume input

**Before:** Resume generation had been moved from Excel input to `jobs.json`, but retained a `pd.isna(url)` check. Running it raised `NameError: name 'pd' is not defined` before processing a job.

**After:** Link validation now checks JSON values directly (`not url` or `url == "No URL"`). Progress reporting and description updates also use the JSON records. The generator can consume the file produced by the search workflow without requiring pandas for that path.

**Location:** `src/apply_for_job/generate_resumes.py`.

### Repair 2: Application browser window size

**Before:** The visible Playwright application window could open larger than the user's 1280 × 800 screen.

**After:** The persistent browser context now requests a 1280 × 800 viewport and passes `--window-size=1280,800` to Chromium.

**Location:** `src/apply_for_job/subagent_apply_job.py`.

## Follow-up capability work

- Add explicit per-job resume selection instead of always processing the first two records.
- Add automated checks for duplicate handling, incomplete job descriptions, and resume generation from JSON.
- Add resilient user-facing error handling around browser and model failures.
