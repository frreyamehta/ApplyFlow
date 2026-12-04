# Apply Flow

An autonomous AI agent for discovering jobs, evaluating opportunities, and automating the job application workflow.

## 🎯 Core Motto
**Search | Understand | Match | Prepare**

The main objective of this repository is to fully automate your job search pipeline:
1. **Search**: Find jobs based on a specific title and location (e.g., LinkedIn).
2. **Match**: Scrape the full job description and evaluate it against your personal `about_me.md` profile using local LLMs.
3. **Save**: Store discovered jobs in `jobs.db` and export them to `jobs.json` for later resume generation.

The current workflow discovers relevant opportunities, evaluates their fit, and stores them locally. Applications are not submitted automatically.

---

## 🚀 Requirements & Setup

This agent runs completely locally. You will need to set up the following dependencies:

### 1. Ollama (LLM Engine)
The agent relies on [Ollama](https://ollama.com/) to analyze job descriptions and compute match percentages against your profile. 
- Install Ollama from [ollama.com](https://ollama.com/download).
- The project specifically requires the **Qwen 2.5 (7B)** model. Download it by running:
  ```bash
  ollama pull qwen2.5:7b
  ```

### 2. Candidate Profile Setup
Create an `about_me.md` file in the root directory of this project. Fill this file with your skills, experience, education, and resume details. The AI will read this file to determine how well you match a job.

### 3. LaTeX Compiler (Resume Generation)
The project can dynamically generate tailored PDF resumes by invoking the system `pdflatex` executable directly. You must install a LaTeX distribution; no Python `pdflatex` package is needed:
- **Windows:** Install [MiKTeX](https://miktex.org/download) or [TeX Live](https://tug.org/texlive/windows.html). Ensure the installation adds `pdflatex` to your system `PATH`.
- **macOS:** Install [MacTeX](https://tug.org/mactex/): `brew install --cask mactex`
- **Linux:** Install TeX Live via your package manager (e.g., `sudo apt install texlive-full` for Ubuntu/Debian).

### 4. Project Installation
Install the Python project and its dependencies in editable mode:
```bash
pip install -e .
```
*(Ensure Playwright browsers are installed for the web scraper: `playwright install chromium`)*

---

## 🛠️ How to Run

You can run the agent directly from your terminal.

**Run interactively (Chat Mode):**
Launch the interactive coordinator agent to search and store jobs. It saves results to `jobs.db` and exports them to `jobs.json`; it does not submit applications:
```bash
apply-flow
```
*Example prompt: "Search for flutter engineer roles in bengaluru"*

**Run the local web UI:**
```bash
apply-flow-ui
```
This opens a browser at `http://127.0.0.1:8000` with an interactive chat, saved jobs list, and resume generation button. Stop the server with `Ctrl+C` in the terminal.

You can also ask factual questions about the candidate profile or project documentation. Answers cite the local source file and line range; when the saved knowledge index does not support an answer, the assistant says “I don't know.” The index is stored locally in `.apply-flow/knowledge.db` and refreshes when its source files change.

### MCP server

Apply Flow exposes the same local knowledge lookup as an MCP tool over stdio. MCP support is optional and requires Python 3.10 or newer (the rest of the project retains its Python 3.8 minimum):

```bash
pip install -e ".[mcp]"
apply-flow-mcp
```

Configure your MCP host to launch `apply-flow-mcp` as a stdio server. It exposes `search_local_knowledge(question)`, which searches the local profile and project documentation, returns file and line citations, and abstains when the index lacks evidence. The server does not submit applications or access remote services.

Generic host configuration:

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

### LangSmith traces

Install the optional tracing dependency on Python 3.10 or newer:

```bash
pip install -e ".[observability]"
```

Add these settings to the ignored local `.env` file, using your LangSmith API key:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-langsmith-api-key
LANGSMITH_PROJECT=apply-flow
```

Start the CLI or web UI and send a request. Its response includes the LangSmith trace URL when the run is recorded. Traces contain the planner's intent and steps and the role execution spans; user messages and answer contents are redacted before upload. Without the optional dependency and credentials, the workflow continues locally and reports that tracing is inactive.

To generate tailored resumes later from the saved `jobs.json` file, run:
```bash
python -m apply_for_job.generate_resumes
```

**Run with arguments:**
```bash
apply-flow "software engineer python" -l "Bangalore, Remote"
```

---

## 👨‍💻 Development

```bash
pip install -e ".[dev]"
pytest
```

## Project documentation

- [Project spec and golden tasks](docs/PROJECT_SPEC.md)
- [Capability map and recorded repairs](docs/CAPABILITY_MAP.md)
- [Standards cards and data governance map](docs/STANDARDS_AND_DATA_GOVERNANCE.md)
