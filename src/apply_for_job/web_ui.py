"""Local browser UI for job search, saved jobs, and resume generation."""

import asyncio
import json
import re
import sqlite3
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .planning import handle_request

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UI_FILE = Path(__file__).with_name("ui") / "index.html"


async def chat_once(message):
    """Run one message and return only assistant-facing text to the UI."""
    result = await handle_request(message)
    return _format_job_matches(result["message"])


def _format_job_matches(reply):
    """Convert a model-produced job-match object to readable UI text."""
    start = reply.find("{")
    end = reply.rfind("}")
    if start < 0 or end < start:
        return reply

    try:
        matches = json.loads(reply[start:end + 1])
    except json.JSONDecodeError:
        return reply
    if not isinstance(matches, dict) or not matches:
        return reply

    formatted = []
    for label, result in matches.items():
        if not isinstance(label, str) or not isinstance(result, str):
            return reply
        score = re.search(r"(\d+(?:\.\d+)?)\s*%", result)
        if not score:
            return reply
        title, separator, company = label.rpartition(" at ")
        if not separator:
            title, company = label, "Company not listed"
        formatted.append(
            f"- {title.strip()} at {company.strip()} — {float(score.group(1)):g}% match"
        )

    prefix = re.sub(r"```(?:json)?\s*$", "", reply[:start]).rstrip()
    suffix = re.sub(r"^\s*```", "", reply[end + 1:]).strip()
    sections = [section for section in (prefix, "Jobs found:\n" + "\n".join(formatted), suffix) if section]
    return "\n\n".join(sections)


class AppHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/jobs":
            db_path = PROJECT_ROOT / "jobs.db"
            jobs = []
            if db_path.exists():
                with sqlite3.connect(db_path) as connection:
                    connection.row_factory = sqlite3.Row
                    jobs = [dict(row) for row in connection.execute(
                        "SELECT * FROM jobs ORDER BY job_id DESC"
                    )]
            return self._send_json({"jobs": jobs})

        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        body = UI_FILE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self._send_json({"error": "Request body must be valid JSON."}, 400)

        if self.path == "/api/chat":
            message = str(payload.get("message", "")).strip()
            if not message:
                return self._send_json({"error": "Enter a message first."}, 400)
            try:
                reply = asyncio.run(chat_once(message))
                return self._send_json({"reply": reply})
            except Exception as exc:
                return self._send_json({"error": str(exc)}, 500)

        if self.path == "/api/resume":
            try:
                import contextlib
                import io
                from .generate_resumes import main as generate_resumes

                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    generate_resumes()
                generation_log = output.getvalue()
                if "Successfully saved LaTeX source to" in generation_log:
                    return self._send_json({
                        "output": (
                            "Limiting to top 2 jobs for resume generation.\n\n"
                            "Resume has been generated! Please paste your .tex file "
                            "into any latex compiler."
                        )
                    })
                return self._send_json({"output": generation_log})
            except SystemExit as exc:
                return self._send_json({
                    "error": f"Resume generation exited with code {exc.code}."
                }, 500)
            except Exception as exc:
                return self._send_json({"error": str(exc)}, 500)

        self.send_error(404)

    def log_message(self, format_string, *args):
        print("[web-ui] " + format_string % args)


def main():
    from dotenv import load_dotenv

    load_dotenv()
    # The existing search code stores its database and profile relative to cwd.
    import os
    os.chdir(PROJECT_ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", 8000), AppHandler)
    url = "http://127.0.0.1:8000"
    print(f"Job Agent UI running at {url} (Ctrl+C to stop)")
    threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Job Agent UI.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
