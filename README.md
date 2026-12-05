# Apply Flow

Apply Flow interactively finds job opportunities, ranks them by estimated similarity to a candidate profile, and creates resumes tailored to selected job descriptions. It saves search results locally for review; it does **not** submit applications.

## Features

- **Job search and fit estimates:** Search LinkedIn by role and location, collect up to five listings, retrieve descriptions when available, and compare them with `about_me.md` using the local Ollama model. Match percentages are estimates, not hiring decisions.
- **Local job tracking:** Save listings in `jobs.db`, export them to `jobs.json`, and deduplicate by application URL. Missing descriptions are reported as unavailable when possible.
- **Tailored resumes:** Generate LaTeX resumes from the candidate profile and saved job descriptions. Resume generation processes at most two jobs per run and uses the next available numbered filename so earlier resumes are preserved. The web UI requires the user to click **Generate resumes**; applications are never submitted.
- **Planner and local execution trace:** A deterministic planner immediately answers greetings with “Hello!” and a fixed list of three core functions. It routes capability questions to the same list, job searches to the job-search role, and factual questions to the knowledge base. Unsupported requests do not call a tool. The terminal prints the plan, execution status, and LangSmith trace link; the web UI shows only the assistant message. Observable events are saved in `.apply-flow/traces.jsonl` without storing the full user message.
- **Cited local knowledge base:** Ask factual questions about `about_me.md` or the top-level `docs/*.md` files. Apply Flow maintains a local SQLite inverted index at `.apply-flow/knowledge.db`, refreshes it when a source changes, cites file paths and line ranges, and says “I don't know” when the indexed sources do not support an answer.
- **MCP tool server:** The optional stdio server exposes `search_local_knowledge(question)` to MCP-compatible hosts. It uses the same local index and citations as the app.
- **Optional LangSmith tracing:** With the SDK and credentials configured, the terminal prints a LangSmith trace link for each chat run. The trace shows planner and role/retrieval spans; prompts and answer content are redacted before upload.
- **Project records:** The capability map records current boundaries and two repairs. Standards cards and the data governance map describe handling rules and the resume-generation approval gate.

## Setup

Use Python 3.10 or newer for the complete agent workflow and optional MCP/LangSmith integrations.

1. Clone the repository and enter its directory:

   ```bash
   git clone https://github.com/frreyamehta/ApplyFlow.git
   cd ApplyFlow
   ```

2. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows PowerShell, activate it with `.venv\Scripts\Activate.ps1`.

3. Install the project, agent runtime packages, and browser driver:

   ```bash
   python -m pip install --upgrade pip
   pip install -e .
   pip install google-adk playwright python-dotenv
   playwright install chromium
   ```

4. Install [Ollama](https://ollama.com/) and download the model used by the agents:

   ```bash
   ollama pull qwen2.5:7b
   ollama list
   ```

   Keep Ollama running while using Apply Flow. Its desktop app usually starts the service automatically; otherwise, start it in a separate terminal with `ollama serve`.

5. Create `about_me.md` in the project root with accurate profile details. It is intentionally ignored by Git and must be created locally.

6. PDF generation is enabled by default in `config.json`. Install a LaTeX distribution with `pdflatex` (for example, MacTeX, MiKTeX, or TeX Live). If Apply Flow cannot find it, add its full path to the ignored `.env` file:

   ```dotenv
   PDFLATEX_PATH=/full/path/to/pdflatex
   ```

   To skip PDFs, set `"compile_pdf": false` in `config.json`.

## Run the app

With the virtual environment active and Ollama running, start the interactive terminal chat:

```bash
apply-flow
```

Example prompts:

```text
Find backend engineer jobs in Dubai
What programming languages are listed in my profile?
What can you do?
```

Start the local web UI:

```bash
apply-flow-ui
```

The UI opens at `http://127.0.0.1:8000`. It includes chat, saved job cards, and the **Generate resumes** approval button. Keep the terminal running while using the UI; stop the server with `Ctrl+C`.

Resume generation can also be run directly from the activated environment:

```bash
python -m apply_for_job.generate_resumes
```

## Optional integrations

### MCP server

Install the MCP extra on Python 3.10 or newer (from the activated project environment):

```bash
pip install -e ".[mcp]"
```

Configure an MCP-compatible host to start `apply-flow-mcp` as a stdio server. Example host configuration:

```json
{
  "mcpServers": {
    "apply-flow": {
      "command": "apply-flow-mcp",
      "args": []
    }
  }
}
```

The server provides one tool, `search_local_knowledge(question)`. It searches the local profile and project documentation, returns cited passages, or abstains. It does not submit applications or access remote services.

### LangSmith traces

Install the observability extra on Python 3.10 or newer (from the activated project environment):

```bash
pip install -e ".[observability]"
```

Add these settings to the ignored local `.env` file:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-langsmith-api-key
LANGSMITH_PROJECT=apply-flow
```

Run a CLI or web chat request. The terminal prints the LangSmith trace URL when the run is recorded; the web UI displays only the assistant message. Trace inputs and outputs are redacted; trace metadata is sent to the configured LangSmith project only when tracing is enabled. If tracing is not configured, the terminal reports what is missing and the request still runs locally.

## Local files

| Path | Purpose |
|---|---|
| `about_me.md` | Candidate profile used for fit scoring, knowledge lookup, and resume drafting; ignored by Git |
| `jobs.db` | Persistent job records |
| `jobs.json` | Export used by resume generation |
| `resume/` | Generated LaTeX and optional PDF files; ignored by Git |
| `.apply-flow/knowledge.db` | Saved local knowledge index; rebuilt when indexed sources change |
| `.apply-flow/traces.jsonl` | Local planner and execution events; excludes full user messages |
| `config.json` | Resume LaTeX and PDF generation options |

## Limits and safety

- LinkedIn can change its page structure or block searches, so results and descriptions may be incomplete.
- A search collects at most five listings; resume generation processes at most two saved jobs.
- Fit percentages are local-model estimates. Missing descriptions or profile data can prevent useful scoring.
- Generated resumes are drafts for the candidate to review. The active workflow does not apply to jobs or send resumes to employers.
- LangSmith is an external service. Only use tracing if you are comfortable sending the redacted trace metadata described above.

## Project documentation

- [Project spec, tools, and golden tasks](docs/PROJECT_SPEC.md)
- [Capability map and recorded repairs](docs/CAPABILITY_MAP.md)
- [Standards cards and data governance map](docs/STANDARDS_AND_DATA_GOVERNANCE.md)

## Development

```bash
pip install -e ".[dev]"
pytest
```
