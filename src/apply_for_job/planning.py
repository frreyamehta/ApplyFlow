"""Deterministic request planning and a concise, persistent execution trace.

The trace records observable decisions and tool outcomes, not private model
reasoning or the user's full message.
"""

import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .subagent_job_search import reset_job_search_flag, run_job_search_agent
from .knowledge_base import answer_question
from .langsmith_tracing import traced_operation, tracing_is_configured, tracing_unavailable_reason

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRACE_FILE = PROJECT_ROOT / ".apply-flow" / "traces.jsonl"


def _is_capabilities_question(message):
    patterns = (
        r"\bwhat can (?:you|apply flow) do\b",
        r"\bwhat do you do\b",
        r"\bwhat are you able to do\b",
        r"\bhow can you help(?: me)?\b",
        r"\bhow may you help(?: me)?\b",
        r"\bhow can you assist(?: me)?\b",
        r"\bwhat can you help me with\b",
        r"\bwhat can (?:i|we) ask you\b",
        r"\bcan you help(?: me)?[?.! ]*$",
        r"\bwhat do you offer\b",
        r"\bhow do you work\b",
        r"\bwhat are you here (?:for|to do)\b",
        r"\bwhat is your purpose\b",
        r"\bwhat (?:are|is) (?:your|the) (?:(?:main|major|three|3) )?(?:capabilities|features|functions|functionalities)\b",
        r"\b(?:list|describe|explain|summarize)\b.{0,30}\b(?:capabilities|features|functions|functionalities|things you can do)\b",
        r"\bwhat are your (?:main|major|three|3) functionalities\b",
    )
    return any(re.search(pattern, message) for pattern in patterns)


@traced_operation("Apply Flow planner", safe_output=True)
def plan_request(message):
    """Choose a supported role and list bounded, user-visible work steps."""
    normalized = message.strip().lower()
    if re.search(r"\b(search|find|look for|show me|search for|apply for)\b", normalized) and re.search(r"\b(job|jobs|role|roles|position|positions|work|opportunities)\b", normalized):
        intent = "job_search"
        steps = ["Classify the request as a job search", "Delegate once to the job search role", "Search up to five listings, save and deduplicate results", "Summarize the result or report a failure"]
    elif _is_capabilities_question(normalized):
        intent = "capabilities"
        steps = ["Classify the request as a capabilities question", "Return the fixed list of three core functions without calling a model or tool"]
    elif re.fullmatch(r"(?:hi|hello|hey|good morning|good afternoon|good evening)[!. ]*", normalized):
        intent = "greeting"
        steps = ["Classify the request as a greeting", "Return a fixed greeting and three core capabilities"]
    elif re.search(r"\b(what|which|who|where|when|why|how|tell me|list|describe|explain|summarize|according to|in my profile|in this project)\b", normalized) or "?" in normalized:
        intent = "knowledge"
        steps = ["Classify the request as a knowledge question", "Retrieve matching passages from the saved local index", "Cite source file and line ranges, or abstain if evidence is insufficient"]
    else:
        intent = "unsupported"
        steps = ["Check whether the request matches a supported job search or greeting", "Explain the supported actions without calling a tool"]
    return {"intent": intent, "steps": steps}


CAPABILITIES_BULLETS = """- Search for job opportunities by role and location.
- Compare job descriptions with your profile and rank opportunities by estimated match percentage.
- Create tailored resume drafts from job descriptions for you to review."""
CAPABILITIES_RESPONSE = "I can help with three main things:\n" + CAPABILITIES_BULLETS + "\n\nI do not submit job applications."
GREETING_RESPONSE = "Hello! I can help you with:\n" + CAPABILITIES_BULLETS + "\n\nI do not submit job applications."

@traced_operation("Job search role")
async def _run_job_search_role(message):
    return await run_job_search_agent(message)


def _write_trace(trace_id, intent, event, status):
    record = {
        "trace_id": trace_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "intent": intent,
        "event": event,
        "status": status,
    }
    try:
        TRACE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with TRACE_FILE.open("a", encoding="utf-8") as trace_file:
            trace_file.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        # A logging failure must not prevent the requested user workflow.
        pass


@traced_operation("Apply Flow request")
async def _handle_request(message):
    """Plan and execute one supported request, returning its action trace."""
    plan = plan_request(message)
    trace_id = uuid.uuid4().hex[:12]
    _write_trace(trace_id, plan["intent"], "plan_created", "ok")

    if plan["intent"] == "capabilities":
        role, operation = None, "capabilities_response"
        fallback = CAPABILITIES_RESPONSE
    elif plan["intent"] == "greeting":
        role, operation = None, "greeting_response"
        fallback = GREETING_RESPONSE
    elif plan["intent"] == "job_search":
        role, operation = _run_job_search_role, "delegate_job_search"
        fallback = "The job search could not be completed. Please try again."
    elif plan["intent"] == "knowledge":
        role, operation = None, "knowledge_lookup"
        fallback = "I don't know based on the indexed sources."
    else:
        role, operation = None, "no_tool_called"
        fallback = "I can greet you, explain what I do, or search for jobs by role and location."

    if plan["intent"] in {"greeting", "capabilities"}:
        status = "ok"
        result = GREETING_RESPONSE if plan["intent"] == "greeting" else CAPABILITIES_RESPONSE
        _write_trace(trace_id, plan["intent"], operation, status)
    elif plan["intent"] == "knowledge":
        try:
            result = answer_question(message)
            status = "ok" if not result.startswith("I don't know") else "abstained"
        except (OSError, sqlite3.Error):
            result, status = "I don't know based on the indexed sources.", "failed"
        _write_trace(trace_id, plan["intent"], operation, status)
    elif role is None:
        status = "skipped"
        result = fallback
    else:
        reset_job_search_flag()
        _write_trace(trace_id, plan["intent"], operation, "started")
        try:
            result = await role(message)
            status = "ok" if result and "failed" not in result.lower() and "error:" not in result.lower() else "failed"
            if status == "failed":
                result = result or fallback
        except Exception:
            status, result = "failed", fallback
        _write_trace(trace_id, plan["intent"], operation, status)

    return {
        "message": result,
        "plan": plan["steps"],
        "status": status,
        "trace_id": trace_id,
    }


async def handle_request(message):
    """Run one planned request and attach a LangSmith link when tracing is enabled."""
    if not tracing_is_configured():
        result = await _handle_request(message)
        result["langsmith_trace"] = None
        result["tracing_note"] = tracing_unavailable_reason()
        return result

    trace_links = []

    def save_trace_link(run):
        try:
            trace_links.append(run.get_url())
        except Exception:
            pass

    try:
        result = await _handle_request(
            message,
            langsmith_extra={
                "enabled": True,
                "project_name": os.getenv("LANGSMITH_PROJECT", "apply-flow"),
                "metadata": {"application": "apply-flow"},
                "tags": ["apply-flow"],
                "on_end": save_trace_link,
            },
        )
    except Exception:
        # Tracing must not cause the request to run twice or expose exception data.
        return {
            "message": "The request failed while LangSmith tracing was enabled. Check the local logs and LangSmith configuration.",
            "plan": [],
            "status": "failed",
            "trace_id": None,
            "langsmith_trace": None,
            "tracing_note": "LangSmith tracing failed",
        }

    result["langsmith_trace"] = trace_links[0] if trace_links else None
    result["tracing_note"] = None if trace_links else "LangSmith trace unavailable (check connectivity and credentials)"
    return result
