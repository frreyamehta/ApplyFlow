"""Optional LangSmith instrumentation with privacy-safe inputs and outputs."""

import os

try:
    from langsmith import traceable
except ImportError:  # LangSmith is an optional extra.
    traceable = None


def _redact_inputs(_inputs):
    """Keep prompts, profile data, and job details out of remote traces."""
    return {"request": "[redacted]"}


def _redact_outputs(_outputs):
    """Keep generated answers and retrieved profile excerpts out of traces."""
    return {"result": "[redacted]"}


def traced_operation(name, *, safe_output=False):
    """Decorate an operation when the optional SDK is installed."""
    if traceable is None:
        def identity(function):
            return function
        return identity
    return traceable(
        name=name,
        process_inputs=_redact_inputs,
        process_outputs=None if safe_output else _redact_outputs,
    )


def tracing_is_configured():
    """Return whether remote tracing has both explicit opt-in and credentials."""
    enabled = os.getenv("LANGSMITH_TRACING", "").strip().lower() in {"1", "true", "yes", "on"}
    return enabled and bool(os.getenv("LANGSMITH_API_KEY")) and traceable is not None


def tracing_unavailable_reason():
    """Explain why tracing is inactive without exposing any credential values."""
    if traceable is None:
        return "Install the optional LangSmith dependency"
    if not os.getenv("LANGSMITH_API_KEY"):
        return "Set LANGSMITH_API_KEY in the local environment"
    if os.getenv("LANGSMITH_TRACING", "").strip().lower() not in {"1", "true", "yes", "on"}:
        return "Set LANGSMITH_TRACING=true in the local environment"
    return "LangSmith tracing is not configured"
